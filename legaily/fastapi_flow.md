# Legaily — FastAPI Microservice Flow (`legaily-doc-ai`)

## Overview

The FastAPI microservice (`legaily-doc-ai`) is the **AI brain** of Legaily. It runs on `http://localhost:8000` and handles all document intelligence:

| Endpoint | What It Does | Service File |
|----------|-------------|-------------|
| `POST /api/process/` | Upload doc → OCR → Summarize | `ocr.py` + `summarizer.py` |
| `POST /api/translate/` | Upload doc → OCR → Translate | `ocr.py` + `translator.py` |
| `POST /api/chat/` | Legal query → RAG → LLM answer | `slre.py` + `rag_engine.py` + `chat.py` |
| `POST /api/qa_summary/` | Q&A over uploaded doc summary | `qa_summary.py` + `rag_engine.py` |
| `POST /api/draft/` | Generate court-ready legal draft | `drafter.py` |

---

## How FastAPI Starts — Server Startup Flow

**Files:** [`run.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/run.py) → [`apps/main.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/main.py)

```
python run.py
        │
        ▼
run.py imports apps.main → app object
        │
        ▼
uvicorn.run(app, host="0.0.0.0", port=8000)
        │
        ▼
main.py: lifespan() fires → PRE-WARMING begins
        │  _get_embeddings()   → loads InLegalBERT into memory
        │  _get_vectorstore()  → loads FAISS index from disk
        │  logs: "SLRE ready: X vectors loaded"
        ▼
CORS Middleware added (allow all origins)
        │
        ▼
router registered at prefix /api
        │
        ▼
Server ready at http://localhost:8000
```

### Pre-Warming — Why It Matters

```python
# main.py — Lines 25–36
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Server startup: pre-warming SLRE models...")
    try:
        from apps.services.slre import _get_embeddings, _get_vectorstore
        _get_embeddings()          # loads InLegalBERT (768-dim embedding model)
        vs = _get_vectorstore()    # loads FAISS index from disk
        logger.info("SLRE ready: %d vectors loaded.", vs.index.ntotal)
    except Exception as e:
        logger.warning("SLRE pre-warm failed (non-fatal): %s", e)
    yield   # ← server is live from here
    logger.info("Server shutdown.")
```

> [!IMPORTANT]
> Without pre-warming, the **first legal query** would be very slow (10–30 seconds) because InLegalBERT and FAISS index need to load. Pre-warming moves this delay to server startup so all user requests are fast.

---

## Settings — All Config in One Place

**File:** [`apps/config/settings.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/config/settings.py)

```python
# settings.py — cached singleton (only loaded once)
@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
```

Key settings used across the whole microservice:

| Setting | Value | Used By |
|---------|-------|---------|
| `host` | `0.0.0.0` | uvicorn server |
| `port` | `8000` | uvicorn server |
| `embedding_model` | `"law-ai/InLegalBERT"` | FAISS embeddings |
| `cohere_api_key` | from `.env` | chat, summarizer, reranker |
| `cohere_chat_model` | `"command-a-03-2025"` | LLM generation |
| `cohere_rerank_model` | `"rerank-english-v3.0"` | FAISS reranking |
| `statutes_index_dir` | `legal_statutes_index/` | SLRE FAISS index |
| `ingest_chunk_size` | `1200` | ingestion chunk size |
| `qa_retrieve_k` | `40` | how many chunks fetched for Q&A |
| `slre_faiss_k` | `10` | how many chunks for legal queries |

---

## ENDPOINT 1 — `POST /api/process/` (Document → OCR → Summary)

**Files:** [`routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) → [`ocr.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/ocr.py) → [`summarizer.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/summarizer.py)

### Flow

```
Frontend uploads a PDF/image file
        │
        ▼ POST /api/process/  { file: <upload>, action: "summarize" }
routes.py (Lines 99–111)
        │
        ▼
ocr.py — extract_text(file)
        │
        ├─ If .pdf:
        │   pdfplumber.open() → page.extract_text()
        │   If page text is blank/short → pytesseract OCR fallback
        │
        ├─ If .jpg / .png:
        │   PIL.Image.open() → pytesseract.image_to_string()
        │
        └─ If .txt:
            content.decode('utf-8')
        │
        ▼
summarizer.py — summarize_text(text)
        │
        ├─ _looks_like_legal_contract(text)?
        │   → _build_legal_contract_prompt() → Cohere LLM
        │   Extracts: Parties, Subject, Payment, Term, Governing Law
        │
        ├─ _looks_like_legal_case(text)?
        │   → _build_legal_case_prompt() → Cohere LLM
        │   Extracts: Case Name, Bench, Issues, Judgment, Key Principles
        │
        └─ Generic document?
            → _build_generic_prompt() → Cohere LLM (short paragraph)
        │
        ▼
Response: { result: "<summary>", full_text: "<raw OCR text>" }
```

### OCR Key Code

```python
# ocr.py — Lines 23–41
if file_extension == 'pdf':
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            # If text is too short → page is a scanned image
            if not page_text or len(page_text.strip()) < 50:
                img = page.to_image(resolution=200).original
                page_text = pytesseract.image_to_string(img)  # OCR fallback
            extracted_pages.append(page_text or "")
```

### Summarizer Key Code

```python
# summarizer.py — Lines 103–147
def summarize_text(text):
    is_contract = _looks_like_legal_contract(text)  # heuristic keyword check
    is_case     = _looks_like_legal_case(text)

    if is_contract:
        message = _build_legal_contract_prompt(text)
    elif is_case:
        message = _build_legal_case_prompt(text)
    else:
        message = _build_generic_prompt(text, length_instruction)

    co = cohere.ClientV2(api_key=cohere_api_key)
    response = co.chat(model=model, messages=[{"role": "user", "content": message}])
    return response.message.content[0].text
```

---

## ENDPOINT 2 — `POST /api/translate/` (Document → OCR → Translation)

**Files:** [`routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) → [`ocr.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/ocr.py) → [`translator.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/translator.py)

### Flow

```
Frontend uploads file + target_language ("Hindi", "Tamil", etc.)
        │
        ▼ POST /api/translate/ { file: <upload>, target_language: "hindi" }
routes.py (Lines 114–152)
        │
        ├─ Validate language is supported
        │  Supported: Hindi, Kannada, Tamil, Telugu, Marathi, Malayalam,
        │             Bengali, Gujarati, Punjabi, Assamese, Urdu, Odia
        │
        ▼
ocr.py — extract_text(file)   ← same OCR as /process
        │
        ▼
translator.py — google_translate_text(text, language_code)
        │  Uses Google Translate API
        │
        ▼
Response: { result: "<translated text>", full_text: "<original OCR text>" }
```

---

## ENDPOINT 3 — `POST /api/chat/` (Legal Query → RAG → Answer)

**Files:** [`routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) → [`slre.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/slre.py) / [`chat.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/chat.py) → [`rag_engine.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/rag_engine.py)

> [!NOTE]
> This is the most complex endpoint. Refer to [`legal_query_flow.md`](file:///Users/piyushkhandelwal/.gemini/antigravity-ide/brain/fc09ba30-41de-42c6-9e87-dc63553712d0/legal_query_flow.md) for the full deep-dive.

### Flow Summary

```
POST /api/chat/ { message: "punishment for murder", history: [...], mode: "detailed" }
        │
        ▼
routes.py — Intent Detection (Lines 65–70)
        │
        │  Regex checks for: ipc, bns, bnss, bsa, section, sec,
        │                     murder, theft, bail, fir, rape, cheat...
        │
   ┌────┴────┐
   │         │
General   Statute Keywords
   │         │
   ▼         ▼
chat.py    slre.py → rag_engine.py
(Cohere    │   InLegalBERT embed query → vector
 direct)   │   FAISS similarity search → top-K chunks
           │   BM25 keyword search → exact matches
           │   Cohere Rerank → best chunks
           │   LEGAL_KNOWLEDGE_BASE → verified metadata
           │   Domain classify (CRIMINAL/CIVIL/GENERAL)
           │   Select CRIMINAL_TEMPLATE / CIVIL / GENERAL
           └─  co.chat(Cohere Command, temp=0.1, max_tokens=1200)
                        │
                        ▼
                6-stage post-processing
                (repair sections, strip summary classification,
                 enforce classification, polish format, guardrails,
                 completeness check)
        │
        ▼
Response: { reply: "<answer>", type: "detailed" | "raw" }
```

---

## ENDPOINT 4 — `POST /api/qa_summary/` (Q&A Over Uploaded Document)

**Files:** [`routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) → [`qa_summary.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/qa_summary.py) → [`rag_engine.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/rag_engine.py)

### Flow

```
User uploads a doc, reads the summary, then asks a question about it
        │
        ▼ POST /api/qa_summary/ { question: "Who are the parties?",
                                  summary_text: "<summary>",
                                  full_text: "<raw OCR>" }
routes.py (Lines 33–45)
        │
        ▼
qa_summary.py — qa_over_summary(summary_text, question, history, full_text)
        │
        ├─ If full_text exists:
        │   rag_engine.keyword_windows(full_text, question)  ← literal search
        │   rag_engine.get_ephemeral_vectorstore(full_text)  ← temp FAISS (per doc)
        │   rag_engine.retrieve_similar(vs, question, k=40)  ← semantic search
        │   rag_engine.rerank_chunks(co, question, hits)     ← Cohere Rerank
        │
        ├─ If only summary_text:
        │   Uses summary directly as context
        │
        ▼
Cohere LLM generates answer grounded in document context
        │
        ▼
Response: { reply: "<answer about the document>" }
```

> [!NOTE]
> `get_ephemeral_vectorstore()` in `rag_engine.py` creates a **temporary per-document FAISS index** with an LRU cache (max 50 docs). It chunks the uploaded document and embeds it in-memory — different from the permanent statute index.

---

## ENDPOINT 5 — `POST /api/draft/` (Legal Draft Generator)

**Files:** [`routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) → [`drafter.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/drafter.py)

### Flow

```
POST /api/draft/ { template_id: "bail_application", data: { name: "...", section: "..." }, refine_tone: false }
        │
        ▼
drafter.py — generate_draft(template_id, data, refine_tone)
        │
        ├─ Load template by template_id
        ├─ Inject user data into template placeholders
        ├─ If refine_tone=true → Cohere LLM polishes the language
        │
        ▼
Response: { result: "<court-ready legal draft>" }
```

---

## Full Architecture — How All Files Connect

```
┌─────────────────────────────────────────────────────────────┐
│                  FastAPI Microservice (port 8000)           │
│                                                             │
│  run.py                                                     │
│    └─ apps/main.py                                          │
│         ├─ lifespan() → pre-warm InLegalBERT + FAISS        │
│         ├─ CORSMiddleware                                    │
│         └─ include_router(router, prefix="/api")            │
│                   │                                         │
│           apps/routes.py                                    │
│           ├─ POST /process/   → ocr.py + summarizer.py      │
│           ├─ POST /translate/ → ocr.py + translator.py      │
│           ├─ POST /chat/      → slre.py / chat.py           │
│           │                      └─ rag_engine.py           │
│           ├─ POST /qa_summary/→ qa_summary.py + rag_engine  │
│           └─ POST /draft/     → drafter.py                  │
│                                                             │
│  apps/config/settings.py  ← all config (lru_cache)         │
│  apps/services/            ← all service logic              │
│    ocr.py        → pdfplumber + pytesseract                 │
│    summarizer.py → Cohere API (legal case/contract/generic) │
│    translator.py → Google Translate API                     │
│    chat.py       → Cohere API (general legal chat)          │
│    slre.py       → Full RAG pipeline (99KB)                 │
│    rag_engine.py → FAISS + InLegalBERT + Cohere Rerank      │
│    qa_summary.py → per-doc ephemeral FAISS + Cohere         │
│    drafter.py    → template-based legal drafting            │
└─────────────────────────────────────────────────────────────┘
```

---

## How FastAPI Differs from Express (Node.js)

Legaily runs **two separate backend servers**:

| | **Express (Node.js)** | **FastAPI (Python)** |
|--|--|--|
| Port | `5001` | `8000` |
| Purpose | Auth + Diary CRUD | All AI/ML features |
| Language | JavaScript | Python |
| Framework | Express.js | FastAPI + Uvicorn |
| DB | MongoDB (Mongoose) | None (uses file-based FAISS) |
| Async model | Event loop (Node) | async/await (Python) |
| Routes file | `routes/authRoutes.js`, `diaryRoutes.js` | `apps/routes.py` |
| JWT Auth | Yes (authMiddleware) | No (open — internal service) |

> [!NOTE]
> The FastAPI server has **no authentication** — it trusts that only the React frontend calls it. The Node.js backend handles all auth. In production, FastAPI should be placed behind an API gateway or have its own token validation.

---

## Request Lifecycle — Step by Step (Example: `/api/process/`)

```
1. React frontend (DocAI page) uploads a PDF
        │
2. HTTP POST to http://localhost:8000/api/process/
   (configured in api.js as API.docAIProcess)
        │
3. Uvicorn (ASGI server) receives the request
        │
4. FastAPI routes it to the @router.post("/process/") handler
   in apps/routes.py
        │
5. routes.py calls:
   text = await extract_text(file)     → ocr.py
   result = summarize_text(text)       → summarizer.py
        │
6. summarizer.py detects document type
   (legal case / contract / generic)
   Builds appropriate prompt
   Calls Cohere API → gets summary
        │
7. routes.py returns:
   { "result": "<summary>", "full_text": "<raw text>" }
        │
8. React renders the summary on screen
```

---

## File Reference Table

| # | File | Role |
|---|------|------|
| 1 | [`run.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/run.py) | Entry point — starts uvicorn with the FastAPI app |
| 2 | [`apps/main.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/main.py) | FastAPI app — lifespan, CORS, router registration |
| 3 | [`apps/routes.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/routes.py) | All 5 endpoint definitions + intent detection logic |
| 4 | [`apps/config/settings.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/config/settings.py) | Centralized config — all paths, models, API keys, RAG params |
| 5 | [`apps/services/ocr.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/ocr.py) | Text extraction from PDF (pdfplumber + pytesseract fallback) and images |
| 6 | [`apps/services/summarizer.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/summarizer.py) | Smart summarization — detects legal case / contract / generic |
| 7 | [`apps/services/translator.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/translator.py) | Google Translate API — 13 Indian languages |
| 8 | [`apps/services/chat.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/chat.py) | Fallback: general legal chat via Cohere (no RAG) |
| 9 | [`apps/services/slre.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/slre.py) | Full RAG pipeline — SLRE orchestrator (99KB) |
| 10 | [`apps/services/rag_engine.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/rag_engine.py) | FAISS load/build, InLegalBERT embed, Cohere rerank, ephemeral per-doc index |
| 11 | [`apps/services/qa_summary.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/qa_summary.py) | Q&A over uploaded document using hybrid retrieval |
| 12 | [`apps/services/drafter.py`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legaily-doc-ai/server/apps/services/drafter.py) | Template-based legal draft generation |

---

> **Interview one-liner:** *"The FastAPI microservice is the AI layer of Legaily. It runs on port 8000 with Uvicorn as the ASGI server. On startup it pre-warms InLegalBERT and FAISS into memory for instant legal query responses. It exposes 5 endpoints — for document OCR+summary, translation, legal RAG chat, document Q&A, and draft generation. All configuration is centralized in settings.py and loaded via an lru_cache singleton."*
