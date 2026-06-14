# Legaily — Legal Query Flow (RAG Pipeline) with Files

## Overview

When a user types a legal query in the chatbot, the request travels through **4 phases**:

| Phase | When | Files |
|-------|------|-------|
| **Phase 0** — Data Pipeline | One-time offline setup | `parse_pdfs.py`, `ingest_ipc.py`, `ingest_ipc_sample.py`, `diagnose_index.py` |
| **Phase 1** — Frontend | Every query | `ChatbotPage.js`, `api.js` |
| **Phase 2** — Backend Routing | Every query | `routes.py`, `chat.py` |
| **Phase 3** — RAG Engine | Every statute query | `slre.py`, `rag_engine.py` |

> [!IMPORTANT]
> **Phase 0 is not part of the live query flow.** It runs once before the server starts to build the FAISS index. Without it, Phase 3 would have nothing to search.

---

## STEP 1 — User Types Query in the UI

**File:** [`ChatbotPage.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/ChatbotPage.js)

The user types something like _"What is punishment for cheating under section 420?"_ and hits Send.

```js
// ChatbotPage.js — Line 125-144
const sendMessage = async () => {
  const text = input.trim();
  ...
  const res = await fetch(CHAT_API, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text, history, mode: 'detailed' }),
  });
};
```

**What happens here:**
- The user message is stored in React state (`messages`)
- `sendMessage()` fires a **HTTP POST** to `CHAT_API`
- Chat history (previous messages) is also sent for context

---

## STEP 2 — API Endpoint is Resolved

**File:** [`src/config/api.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/config/api.js)

```js
// api.js — Line 20
chat: `${DOC_AI_URL}/api/chat`,
// DOC_AI_URL defaults to http://localhost:8000
```

**So the request goes to:** `POST http://localhost:8000/api/chat/`

This points to the **FastAPI microservice** running in `legaily-doc-ai`.

---

## STEP 3 — FastAPI Receives the Request & Decides Route

**File:** [`legaily-doc-ai/server/apps/routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py)

```python
# routes.py — Lines 55–96
@router.post("/chat/")
async def chat_endpoint(body: ChatRequest):
    msg = (body.message or "").strip()
    section_number, code_hint = _extract_section_query(msg)

    use_slre = bool(
        section_number
        or re.search(r"\b(ipc|bns|bnss|bsa|section|sec\.?)\b", msg, re.I)
        or re.search(r"\b(murder|theft|bail|fir|rape|cheat|fraud|assault)\b", msg, re.I)
    )
```

**Decision Logic (Intent Detection):**

| Condition | Route |
|-----------|-------|
| Query contains **IPC/Section/BNS** keywords OR legal crime words | → **SLRE Pipeline** (full RAG) |
| General legal question (e.g., "What is a contract?") | → **Fallback Chat** (Cohere AI) |

---

## STEP 4A — If General Chat (No Statute Intent)

**File:** [`legaily-doc-ai/server/apps/services/chat.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/chat.py)

```python
# chat.py — Lines 8-45
LEGAL_SYSTEM_PROMPT = """You are a helpful Legal AI Assistant focused on Indian law..."""

def chat(message: str, history: list[dict] | None = None) -> str:
    co = cohere.ClientV2(api_key=api_key)
    messages = [{"role": "system", "content": LEGAL_SYSTEM_PROMPT}]
    # append history + user message
    response = co.chat(model=model, messages=messages)
    return response.message.content[0].text
```

**What happens:** Cohere's LLM answers directly using a legal system prompt. No RAG, no FAISS. Simple conversational fallback.

---

## STEP 4B — If Legal Statute Query → SLRE + RAG Pipeline

**File:** [`legaily-doc-ai/server/apps/services/slre.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/slre.py) (99KB — the brain of the system)

```python
# routes.py calls:
result = get_structured_response(msg, body.mode, fast=True)
```

Inside `slre.py`, the pipeline does:

### 4B.1 — Section Number Extraction
```python
# Parses "section 420" → section_number = "420"
# Or maps "cheating" → Section 420 via CRIME_KEYWORD_MAP
section_number, code_hint = _extract_section_query(msg)
```

### 4B.2 — Cache Check (SHA-256)
```python
# If this exact query was answered before → return instantly from cache
cache_key = hashlib.sha256(f"{query}:{mode}".encode()).hexdigest()
```

### 4B.3 — RAG Retrieval via `rag_engine.py`

**File:** [`legaily-doc-ai/server/apps/services/rag_engine.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/rag_engine.py)

```python
# rag_engine.py — Step A: Load Embeddings
def get_embeddings(settings):
    _embeddings = HuggingFaceEmbeddings(model_name=settings.embedding_model)
    # model_name = "law-ai/InLegalBERT"
    return _embeddings

# Step B: Load the pre-built FAISS index
def load_faiss_index(index_dir: Path, settings):
    return FAISS.load_local(str(index_dir), embeddings, ...)
    # Loads from: legal_statutes_index/

# Step C: Semantic search — find top-K similar chunks
def retrieve_similar(vectorstore, query, k):
    docs = vectorstore.similarity_search(query, k=k)
    return [d.page_content for d in docs]

# Step D: Cohere Reranking — pick best chunks
def rerank_chunks(co_client, query, chunks, model, top_n):
    response = co_client.rerank(model=model, query=query, documents=chunks)
    return [chunks[r.index] for r in response.results]
```

**3 substeps inside retrieval:**

| Substep | What Happens | Tool |
|---------|-------------|------|
| **Literal Search** | `keyword_windows()` — regex matches literal legal terms in corpus | Python regex |
| **Semantic Search** | Query → vector via InLegalBERT → FAISS similarity search | FAISS + InLegalBERT |
| **Reranking** | All candidate chunks ranked by semantic relevance | Cohere Rerank API |

---

### 4B.4 — Knowledge Base Enrichment (Back in `slre.py`)

```python
# slre.py has a hardcoded LEGAL_KNOWLEDGE_BASE dict:
LEGAL_KNOWLEDGE_BASE = {
    "420": {
        "title": "Cheating and dishonestly inducing delivery of property",
        "bailable": "Non-bailable",
        "cognizable": "Cognizable",
        "punishment": "Imprisonment up to 7 years + fine",
        "bns_equivalent": "Section 318 BNS"
    },
    ...
}
```

The retrieved RAG passages are **cross-referenced** with this verified knowledge base. This ensures:
- Bailability status is always accurate
- Punishment details are never hallucinated
- BNS (new law) equivalents are correctly included

---

### 4B.5 — LLM Generation

```python
# Enriched context + user query → structured prompt → LLM generates answer
prompt_template = """
As a legal chatbot specializing in the Indian Penal Code:
CONTEXT: {context}       ← retrieved IPC passages
CHAT HISTORY: {chat_history}
QUESTION: {question}     ← user's original query
ANSWER: [bullet points]
"""
# LLM used: Mistral-7B via Together AI (BharatLAW)
#            OR Cohere Command (legaily-doc-ai)
```

---

## STEP 5 — Response Sent Back & Rendered

**File:** [`ChatbotPage.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/ChatbotPage.js)

```js
// ChatbotPage.js — Lines 151-153
const reply = data.reply ?? 'No response.';
const resType = data.type ?? 'raw';  // "structured" or "raw"
setMessages((prev) => [...prev, { role: 'assistant', content: reply, type: resType }]);
```

```js
// Rendering — Lines 17-92
function renderFormattedOutput(content, type = 'raw') {
  if (type === 'structured' && Array.isArray(content)) {
    // Renders: Section title, Description, Punishment, Bailable, Cognizable
  }
  // OR renders raw markdown-style text with bold headings
}
```

**Two response modes:**

| Type | When | How Rendered |
|------|------|-------------|
| `structured` | Statute query (SLRE path) | Cards with Section, Punishment, Bailable, Cognizable |
| `raw` | General chat (fallback) | Formatted markdown-style text |

---

## PHASE 0 — Data Pipeline (One-Time Offline Setup)

Before the server can handle any queries, the FAISS vector database must be built. This is a **one-time offline process** involving 4 scripts that run in sequence:

```
Raw Law PDFs (IPC, BNS, BNSS, BSA)
        │
        ▼  parse_pdfs.py         ← Step 1: PDF → .txt
    .txt files in data/
        │
        ▼  ingest_ipc_sample.py  ← Step 2a: Quick dev test (2000 lines only)
        │  ingest_ipc.py         ← Step 2b: Full production ingestion
        │
        ▼  FAISS index saved to legal_statutes_index/
        │
        ▼  diagnose_index.py     ← Step 3: Verify index quality
        │
        ▼  [Server starts — slre.py loads index at runtime]
```

---

### Step 1 — [`parse_pdfs.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/parse_pdfs.py) — PDF → Text

```python
# Uses pdfplumber to extract raw text from statute PDF files
with pdfplumber.open(pdf_path) as pdf:
    for page in pdf.pages:
        text = page.extract_text()
# Saves each PDF as a .txt file in the data/ directory
f.write("\n\n".join(full_text))
```

**Why it exists:** The IPC, BNS, BNSS and BSA statutes are distributed as PDFs. This script converts them to plain text so they can be chunked and embedded.

---

### Step 2a — [`ingest_ipc_sample.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/ingest_ipc_sample.py) — Quick Dev Test

```python
# Takes ONLY the first 2000 lines from the IPC file — fast test
content = "".join([next(f) for _ in range(2000)])
# Smaller chunks for rapid testing
splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
# Saves to ipc_sample_index/ (NOT the real production index)
rag_engine.save_faiss_index(vectorstore, index_dir)
```

**Why it exists:** Lets developers verify the full pipeline works without waiting for hours of full ingestion. Saves to a separate `ipc_sample_index/` so it doesn't overwrite the production index.

---

### Step 2b — [`ingest_ipc.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/ingest_ipc.py) — Full Production Ingestion

```python
# Loads ALL .txt files from the data/ directory (full statutes)
files = [f for f in os.listdir(data_dir) if f.endswith('.txt')]
for filename in files:
    loader = TextLoader(str(file_path), encoding='utf-8')
    documents = loader.load()
    doc.metadata["source_file"] = filename   # tag each chunk with its source

# Splits into overlapping chunks using production settings
splitter = RecursiveCharacterTextSplitter(
    chunk_size=settings.ingest_chunk_size,
    chunk_overlap=settings.ingest_chunk_overlap,
)
# Embeds with InLegalBERT and saves the real FAISS index
rag_engine.build_faiss_from_documents(docs, settings)
rag_engine.save_faiss_index(vectorstore, index_dir)  # → legal_statutes_index/
```

**Why it exists:** Creates the **real FAISS index** that `slre.py` loads at runtime. This is the actual database every live query searches against.

---

### Step 3 — [`diagnose_index.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/diagnose_index.py) — Verify the Index

```python
# Loads the built index and runs a test search
vectorstore = rag_engine.load_faiss_index(settings.statutes_index_dir, settings)
docs = vectorstore.similarity_search("cheating", k=15)
for doc in docs:
    print(f"Law: {doc.metadata.get('law_name')} | Section: {doc.metadata.get('section_number')}")
    print(f"Content: {doc.page_content[:150]}...")
```

**Why it exists:** A developer debug tool. After running `ingest_ipc.py`, you run this to confirm the right IPC sections are being retrieved — e.g., does "cheating" actually return Section 420? If not, the ingestion had an issue.

---

### Also: [`BharatLAW/Ingest.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/BharatLAW/Ingest.py) & [`ingest_legal_data.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/ingest_legal_data.py)

These are older/alternative ingestion scripts:
- `BharatLAW/Ingest.py` — for the Streamlit prototype, saves to `ipc_embed_db/`
- `ingest_legal_data.py` — the main FastAPI ingestor with full metadata tagging (law_name, section_number, section_type, contains_punishment)

The saved indices live at:
- `BharatLAW/ipc_embed_db/` — Streamlit version
- `legaily-doc-ai/server/legal_statutes_index/` — Production FastAPI version

---

## What is BM25?

**BM25 (Best Match 25)** is a **keyword-based ranking algorithm** — the gold standard for traditional text search (used by Elasticsearch, Google internally, etc.).

### How it works (simple)

Given a query like `"cheating section 420"`, BM25 scores every document in the corpus based on:
1. **Term Frequency (TF)** — how often the word "cheating" appears in a document
2. **Inverse Document Frequency (IDF)** — how rare the word is across all documents (rare words score higher)
3. **Document length normalization** — shorter documents that match aren't over-penalized

```
BM25 Score = Σ IDF(word) × (TF × (k1+1)) / (TF + k1 × (1 - b + b × docLen/avgDocLen))
```
_(k1 and b are tuning constants — you don't need to memorize this formula)_

### BM25 vs FAISS (Semantic Search) — Key Difference

| | **BM25** | **FAISS (InLegalBERT)** |
|--|--|--|
| Type | Keyword/Lexical match | Semantic/Meaning match |
| Understands synonyms? | ❌ No | ✅ Yes |
| Exact term match | ✅ Perfect | ❌ May miss exact terms |
| Speed | Very fast | Slower (vector math) |
| Example | "section 420" → finds docs with literal "420" | "cheating crime" → finds Section 420 even without exact words |

### Why Legaily Uses BOTH (Hybrid Search)

In [`rag_engine.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/rag_engine.py), the BM25 index is loaded alongside FAISS:

```python
# slre.py — Line 80
_bm25_data = rag_engine.load_bm25_bundle(get_settings().statutes_index_dir)
# Loads bm25_index.pkl from legal_statutes_index/
```

- **BM25** catches exact legal terms: `"IPC 302"`, `"Section 124A"`, `"BNSS"` — terms that must match literally
- **FAISS** catches semantic meaning: `"what happens if I kill someone"` → maps to Section 302 even without the word "kill" in the statute
- **Cohere Reranker** then picks the best results from both combined pools

> **Interview one-liner:** *"We use BM25 for exact keyword recall and FAISS for semantic understanding — together they form a hybrid retrieval system that is both precise and intelligent. Cohere Rerank then picks the best results from the combined pool."*

---

## Full Flow Summary (Updated)

```
═══════════════════════════════════════════════
PHASE 0 — ONE-TIME DATA PIPELINE (Offline)
═══════════════════════════════════════════════
Raw Law PDFs (IPC, BNS, BNSS, BSA)
        │
        ▼  parse_pdfs.py
    .txt files in data/
        │
        ▼  ingest_ipc_sample.py (dev test)
        │  ingest_ipc.py        (production)
        │  ingest_legal_data.py (with full metadata)
        │
        ▼  FAISS index + BM25 index saved to legal_statutes_index/
        │
        ▼  diagnose_index.py   (verify index quality)

═══════════════════════════════════════════════
PHASE 1-3 — LIVE QUERY FLOW (Every Request)
═══════════════════════════════════════════════
User Types Query
        │
        ▼
ChatbotPage.js (React)
  → sendMessage() → POST /api/chat/
        │
        ▼
api.js → http://localhost:8000/api/chat/
        │
        ▼
routes.py (FastAPI)
  → Intent Detection (regex)
        │
   ┌────┴────┐
   │         │
General   Statute Query
   │         │
   ▼         ▼
chat.py    slre.py
(Cohere)   │
           ├─ Extract Section Number
           ├─ Check SHA-256 Cache
           ├─ rag_engine.py
           │   ├─ InLegalBERT → embed query → vector
           │   ├─ FAISS semantic search → top-K chunks
           │   ├─ BM25 keyword search → exact matches
           │   ├─ keyword_windows() literal regex search
           │   └─ Cohere Rerank → best chunks from all 3
           ├─ LEGAL_KNOWLEDGE_BASE enrichment
           ├─ Domain detection (CRIMINAL / CIVIL / GENERAL)
           ├─ Select prompt template (CRIMINAL_TEMPLATE etc.)
           └─ Cohere Command LLM generates answer
                │
                ▼
           6-stage post-processing
           (repair, guardrails, format)
                │
                ▼
        ChatbotPage.js
  → renderFormattedOutput()
  → Display to User (Section, Punishment, Bailable, Cognizable)
```

---

## File Reference Table

### 🔴 Phase 0 — Data Pipeline (One-Time Offline)

| # | File | Role |
|---|------|------|
| 1 | [`parse_pdfs.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/parse_pdfs.py) | Converts statute PDFs → `.txt` files using pdfplumber |
| 2 | [`ingest_ipc_sample.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/ingest_ipc_sample.py) | Dev test: ingests first 2000 lines into `ipc_sample_index/` |
| 3 | [`ingest_ipc.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/ingest_ipc.py) | Full ingestion: all `.txt` files → FAISS `ipc_index_dir/` |
| 4 | [`ingest_legal_data.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/ingest_legal_data.py) | Main production ingestor with metadata (law_name, section_number, section_type) → `legal_statutes_index/` |
| 5 | [`diagnose_index.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/diagnose_index.py) | Debug tool: runs test search on built index to verify quality |
| 6 | [`BharatLAW/Ingest.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/BharatLAW/Ingest.py) | Streamlit prototype ingestor → `ipc_embed_db/` |
| - | `legal_statutes_index/` | Production FAISS + BM25 index (on disk) |
| - | `ipc_embed_db/` | Streamlit FAISS index (on disk) |

### 🟢 Phase 1–3 — Live Query Flow (Every Request)

| # | File | Role |
|---|------|------|
| 7 | [`ChatbotPage.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/ChatbotPage.js) | React UI — input, fetch, render |
| 8 | [`src/config/api.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/config/api.js) | API endpoint config (`API.chat` → `http://localhost:8000/api/chat`) |
| 9 | [`routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) | FastAPI `/chat/` — intent detection + routing to SLRE or fallback |
| 10 | [`slre.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/slre.py) | Structured Legal Response Engine — full RAG orchestrator (99KB) |
| 11 | [`rag_engine.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/rag_engine.py) | FAISS + BM25 load, InLegalBERT embed, Cohere rerank |
| 12 | [`chat.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/chat.py) | Fallback: general legal chat via Cohere API (no RAG) |
