"""
Unified RAG layer: TEI embeddings + Qdrant + optional Cohere rerank.
Used by statute search (SLRE) and uploaded-document Q&A.
"""
from __future__ import annotations

import hashlib
import logging
import os
import pickle
import re
from collections import OrderedDict
from pathlib import Path
from typing import Any

import cohere
import httpx
import redis
from langchain_core.embeddings import Embeddings
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client import QdrantClient

from apps.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)

_embeddings: Embeddings | None = None
_ephemeral_cache: OrderedDict[str, QdrantVectorStore] = OrderedDict()
_qdrant_client: QdrantClient | None = None
_redis_client: redis.Redis | None = None


class TEIEmbeddings(Embeddings):
    """Calls a remote embedding server (TEI or Legaily embedding_server) over HTTP."""

    def __init__(
        self,
        base_url: str,
        *,
        batch_size: int = 32,
        timeout: float = 120.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.batch_size = batch_size
        self.timeout = timeout
        self._client = httpx.Client(timeout=self.timeout)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        embeddings: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            embeddings.extend(self._embed_batch(texts[i : i + self.batch_size]))
        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self._embed_batch([text])[0]

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        response = self._client.post(f"{self.base_url}/embed", json={"inputs": texts})
        response.raise_for_status()
        return response.json()


def _get_redis() -> redis.Redis | None:
    global _redis_client
    if _redis_client is None:
        redis_url = os.environ.get("REDIS_URL", "").strip()
        if not redis_url:
            return None
        _redis_client = redis.from_url(redis_url, decode_responses=True)
    return _redis_client


def get_qdrant_client() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        settings = get_settings()
        _qdrant_client = QdrantClient(url=settings.qdrant_url)
    return _qdrant_client


def get_embeddings(settings: Settings | None = None) -> Embeddings:
    global _embeddings
    settings = settings or get_settings()
    if _embeddings is None:
        tei_url = settings.tei_url.strip()
        if tei_url:
            logger.info("Connecting to TEI embedding server at: %s", tei_url)
            _embeddings = TEIEmbeddings(
                tei_url,
                batch_size=settings.tei_batch_size,
            )
        else:
            logger.info("Loading local embedding model: %s", settings.embedding_model)
            _embeddings = HuggingFaceEmbeddings(model_name=settings.embedding_model)
    return _embeddings


def get_collection_point_count(collection_name: str) -> int:
    client = get_qdrant_client()
    if not client.collection_exists(collection_name):
        return 0
    info = client.get_collection(collection_name)
    return info.points_count or 0


def load_qdrant_index(collection_name: str, settings: Settings | None = None) -> QdrantVectorStore:
    settings = settings or get_settings()
    embeddings = get_embeddings(settings)
    client = get_qdrant_client()
    return QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
    )


def load_bm25_bundle(index_dir: Path) -> dict[str, Any] | None:
    bm25_path = Path(index_dir) / "bm25_index.pkl"
    if not bm25_path.is_file():
        logger.warning("BM25 index not found at %s. Running without BM25.", bm25_path)
        return None
    with open(bm25_path, "rb") as f:
        return pickle.load(f)


def build_qdrant_from_documents(
    docs,
    collection_name: str,
    settings: Settings | None = None,
) -> QdrantVectorStore:
    settings = settings or get_settings()
    embeddings = get_embeddings(settings)
    return QdrantVectorStore.from_documents(
        docs,
        embeddings,
        url=settings.qdrant_url,
        collection_name=collection_name,
    )


def build_qdrant_from_text(
    text: str,
    collection_name: str,
    *,
    chunk_size: int,
    chunk_overlap: int,
    settings: Settings | None = None,
) -> QdrantVectorStore:
    settings = settings or get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(text.strip())
    if not chunks:
        chunks = [text.strip()]
    embeddings = get_embeddings(settings)
    return QdrantVectorStore.from_texts(
        chunks,
        embeddings,
        url=settings.qdrant_url,
        collection_name=collection_name,
    )


def build_qdrant_from_texts(
    texts: list[str],
    collection_name: str,
    *,
    chunk_size: int,
    chunk_overlap: int,
    metadatas: list[dict] | None = None,
    settings: Settings | None = None,
) -> QdrantVectorStore:
    settings = settings or get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[str] = []
    chunk_metadatas: list[dict] = []
    for i, text in enumerate(texts):
        text = text.strip()
        if not text:
            continue
        meta = (metadatas[i] if metadatas and i < len(metadatas) else {}) or {}
        for chunk in splitter.split_text(text) or [text]:
            chunks.append(chunk)
            chunk_metadatas.append(meta)

    if not chunks:
        raise ValueError("No text chunks to ingest.")

    embeddings = get_embeddings(settings)
    return QdrantVectorStore.from_texts(
        chunks,
        embeddings,
        metadatas=chunk_metadatas,
        url=settings.qdrant_url,
        collection_name=collection_name,
    )


def get_ephemeral_vectorstore(
    document_text: str,
    *,
    chunk_size: int,
    chunk_overlap: int,
    cache_max: int,
    settings: Settings | None = None,
) -> QdrantVectorStore:
    """LRU-cached Qdrant collection per document hash (for PDF Q&A)."""
    settings = settings or get_settings()
    cache_key = hashlib.sha256(document_text.encode("utf-8")).hexdigest()[:16]
    collection_name = f"ephemeral_{cache_key}"

    if cache_key in _ephemeral_cache:
        vs = _ephemeral_cache.pop(cache_key)
        _ephemeral_cache[cache_key] = vs
        return vs

    client = get_qdrant_client()
    redis_client = _get_redis()
    redis_key = f"ephemeral_vs:{cache_key}"

    if client.collection_exists(collection_name):
        logger.debug("Reusing existing ephemeral Qdrant collection: %s", collection_name)
        vs = load_qdrant_index(collection_name, settings)
        _ephemeral_cache[cache_key] = vs
        if redis_client:
            redis_client.setex(redis_key, settings.ephemeral_cache_ttl, collection_name)
        return vs

    if redis_client and redis_client.exists(redis_key):
        if client.collection_exists(collection_name):
            vs = load_qdrant_index(collection_name, settings)
            _ephemeral_cache[cache_key] = vs
            return vs
        redis_client.delete(redis_key)

    vs = build_qdrant_from_text(
        document_text,
        collection_name=collection_name,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        settings=settings,
    )
    _ephemeral_cache[cache_key] = vs
    if redis_client:
        redis_client.setex(redis_key, settings.ephemeral_cache_ttl, collection_name)

    while len(_ephemeral_cache) > cache_max:
        old_key, _ = _ephemeral_cache.popitem(last=False)
        try:
            client.delete_collection(f"ephemeral_{old_key}")
            if redis_client:
                redis_client.delete(f"ephemeral_vs:{old_key}")
        except Exception as e:
            logger.warning("Could not delete old ephemeral collection %s: %s", old_key, e)

    return vs


def retrieve_similar(
    vectorstore: QdrantVectorStore,
    query: str,
    k: int,
) -> list[str]:
    docs = vectorstore.similarity_search(query, k=k)
    return [d.page_content for d in docs]


def rerank_chunks(
    co_client: cohere.ClientV2,
    query: str,
    chunks: list[str],
    *,
    model: str,
    top_n: int,
) -> list[str]:
    if not chunks:
        return []
    top_n = min(top_n, len(chunks))
    response = co_client.rerank(
        model=model,
        query=query,
        documents=chunks,
        top_n=top_n,
    )
    return [chunks[r.index] for r in response.results]


def retrieve_with_rerank(
    vectorstore: QdrantVectorStore,
    query: str,
    co_client: cohere.ClientV2,
    *,
    retrieve_k: int,
    rerank_top_n: int,
    rerank_model: str,
) -> str:
    candidates = retrieve_similar(vectorstore, query, retrieve_k)
    if not candidates:
        return ""
    ranked = rerank_chunks(
        co_client,
        query,
        candidates,
        model=rerank_model,
        top_n=rerank_top_n,
    )
    return "\n\n---\n\n".join(ranked)


_STOPWORDS = frozenset(
    {
        "what", "does", "mean", "about", "this", "that", "with", "from", "have",
        "been", "were", "will", "would", "could", "should", "tell", "please",
        "document", "case", "file", "second", "third", "first", "only", "also",
        "but", "the", "pdf", "means", "mean", "your", "question", "asked",
    }
)


def _terms_from_question(question: str) -> list[str]:
    """Important tokens/acronyms from the user's question for literal PDF search."""
    terms: list[str] = []
    seen: set[str] = set()

    def add(t: str) -> None:
        t = t.strip()
        if len(t) < 2:
            return
        key = t.lower()
        if key in seen or key in _STOPWORDS:
            return
        seen.add(key)
        terms.append(t)

    for acr in re.findall(r"\b[A-Z][A-Z0-9]{1,}\b", question):
        add(acr)
    for word in re.findall(r"\b[A-Za-z][A-Za-z0-9&.'-]{2,}\b", question):
        add(word)
    return terms


def keyword_windows(
    full_text: str,
    question: str,
    *,
    window: int = 550,
    max_hits: int = 8,
) -> list[str]:
    """
    Find passages in the PDF text that literally contain words from the question
    (e.g. SEML, NCLAT) — works for any uploaded document.
    """
    if not full_text or not question:
        return []

    snippets: list[str] = []
    seen_span: set[tuple[int, int]] = set()

    for term in _terms_from_question(question):
        for m in re.finditer(re.escape(term), full_text, re.IGNORECASE):
            start = max(0, m.start() - window)
            end = min(len(full_text), m.end() + window)
            span_key = (start // 200, end // 200)
            if span_key in seen_span:
                continue
            seen_span.add(span_key)
            snippet = full_text[start:end].strip()
            if snippet and snippet not in snippets:
                snippets.append(snippet)
            if len(snippets) >= max_hits:
                return snippets
    return snippets


def retrieve_for_document(
    full_text: str,
    question: str,
    co_client: cohere.ClientV2,
    settings: Settings | None = None,
) -> str:
    """
    Hybrid retrieval for open-ended PDF Q&A: literal keyword hits + Qdrant + rerank.
    """
    settings = settings or get_settings()
    parts: list[str] = []

    kw = keyword_windows(full_text, question)
    if kw:
        parts.append(
            "=== PDF PASSAGES (matched words from your question) ===\n"
            + "\n\n---\n\n".join(kw)
        )

    vs = get_ephemeral_vectorstore(
        full_text,
        chunk_size=settings.qa_chunk_size,
        chunk_overlap=settings.qa_chunk_overlap,
        cache_max=settings.qa_cache_max,
        settings=settings,
    )
    semantic_hits = retrieve_similar(vs, question, settings.qa_retrieve_k)
    if semantic_hits:
        ranked = rerank_chunks(
            co_client,
            question,
            semantic_hits,
            model=settings.cohere_rerank_model,
            top_n=settings.qa_rerank_top_n,
        )
        if ranked:
            parts.append(
                "=== PDF PASSAGES (semantic search) ===\n" + "\n\n---\n\n".join(ranked)
            )

    return "\n\n".join(parts) if parts else full_text[:25000]
