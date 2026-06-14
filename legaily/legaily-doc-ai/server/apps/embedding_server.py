"""
Dedicated embedding server for horizontal scaling.
Loads InLegalBERT once; multiple FastAPI workers call POST /embed over HTTP.
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from langchain_huggingface import HuggingFaceEmbeddings
from pydantic import BaseModel

app = FastAPI(title="Legaily Embedding Server")

_model_name = os.getenv("EMBEDDING_MODEL", "law-ai/InLegalBERT")
_embeddings = HuggingFaceEmbeddings(model_name=_model_name)


class EmbedRequest(BaseModel):
    inputs: str | list[str]


@app.get("/health")
def health():
    return {"status": "ok", "model": _model_name}


@app.post("/embed")
def embed(req: EmbedRequest):
    texts = [req.inputs] if isinstance(req.inputs, str) else req.inputs
    return _embeddings.embed_documents(texts)
