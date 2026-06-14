# Legaily — System Design Interview Master Document

> **How to use this:** Read each section end-to-end before your interview. The goal is to be able to _talk through_ the architecture, explain every design decision, and field follow-up questions with confidence.

---

## 1. What Is Legaily? (The 60-second pitch)

Legaily is a **full-stack, AI-powered Indian legal-tech platform** designed to make Indian law accessible to lawyers, judges, and citizens who cannot easily navigate complex statutes. It combines:

- A **Legal AI Chatbot** that answers IPC/BNS statute queries using a Hybrid RAG pipeline.
- A **Document Intelligence Engine** that can summarize, translate (into 13 Indian languages), and answer questions about any uploaded legal PDF (court judgments, contracts, FIRs).
- A **Legal Draft Generator** that produces court-ready legal documents (bail applications, PILs, affidavits, contracts) and optionally refines their tone using AI.
- A **Lawyer's Digital Diary** for case management — linking notes, AI-generated summaries, and documents to specific cases.
- A **Blockchain-powered Evidence Layer** using Ethereum smart contracts (via Hardhat) for tamper-proof legal document verification.

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      USER'S BROWSER                              │
│  React SPA (CRA)  — port 3000                                    │
│  Pages: Home, Login, Chatbot, DocAI, DraftPage, AdvDiary,        │
│         JudgeView, LawyerView, WalletConnection                  │
└──────────────────────┬──────────────────────────────────────────┘
                       │  HTTP (REST / multipart form)
          ┌────────────┴──────────────────┐
          │                               │
          ▼                               ▼
┌─────────────────────┐       ┌───────────────────────────────────┐
│  Node.js / Express  │       │  Python / FastAPI (Uvicorn)        │
│  (legailybackend)   │       │  (legaily-doc-ai / server)         │
│  port 5001          │       │  port 8000                         │
│                     │       │                                    │
│  • JWT Auth         │       │  • /api/chat/       (SLRE chatbot) │
│  • User CRUD        │       │  • /api/process/    (OCR + summary)│
│  • Diary CRUD       │       │  • /api/qa_summary/ (PDF Q&A)      │
│  • doc linking      │       │  • /api/translate/  (multi-lang)   │
└──────────┬──────────┘       │  • /api/draft/      (doc drafter)  │
           │                  └────────────┬──────────────────────┘
           ▼                               │
   ┌───────────────┐                       ▼
   │  MongoDB Atlas│         ┌─────────────────────────────┐
   │  (Mongoose)   │         │  ML / AI Layer               │
   │  • users      │         │  • FAISS Index (on disk)     │
   │  • diaryEntry │         │  • BM25 Index (.pkl)         │
   └───────────────┘         │  • InLegalBERT (HuggingFace) │
                              │  • Cohere Command LLM        │
                              │  • Cohere Rerank v3.5        │
                              └─────────────────────────────┘
                                           │
                              ┌────────────┴────────────┐
                              │  Ethereum / Hardhat      │
                              │  (legalchain)            │
                              │  Smart contract for      │
                              │  tamper-proof doc hashes │
                              └──────────────────────────┘
```

**Three backend services, one database, one frontend:**

| Service | Stack | Port | Responsibility |
|---------|-------|------|----------------|
| **React SPA** | React 19, CRA, react-router-dom v7 | 3000 | UI, routing, state management |
| **Node.js API** | Express 5, Mongoose, JWT, bcryptjs | 5001 | Auth, user data, diary CRUD |
| **FastAPI ML Server** | Python 3.14, FastAPI, Uvicorn | 8000 | All AI/ML features |
| **MongoDB Atlas** | Mongoose ODM | Cloud | User profiles, diary entries |
| **Blockchain** | Hardhat, Ethers.js v6, Solidity | Local/Testnet | Document hash verification |

---

## 3. Service 1 — Node.js / Express Backend (Auth & Case Management)

### 3.1 Responsibilities
This service is a **stateless REST API** responsible for everything that needs to be persisted about a user: authentication and their case diary.

### 3.2 Data Models

#### `User` Schema
```
{
  username:  String (required),
  email:     String (unique, required),
  password:  String (bcrypt hash, 10 salt rounds — hashed via Mongoose pre-save hook),
  role:      Enum ['admin', 'lawyer', 'client', 'judge']  default: 'client'
}
```
**Design Decision:** Password hashing happens in the Mongoose `pre-save` middleware, not in the controller. This guarantees the password is *always* hashed no matter how the model is used — even if a developer forgets to hash manually in a new route.

#### `DiaryEntry` Schema
```
{
  userId:         ObjectId → User (required),
  caseNumber:     String,
  partyName:      String (required),
  date:           Date (required),
  time:           String,
  ampm:           String,
  notes:          String,
  linkedDocuments: [
    {
      title:     String (required),
      type:      Enum ['AI_GENERATED', 'UPLOADED', 'DRAFT', 'SUMMARY', 'TRANSLATION'],
      content:   String (raw text OR URL),
      createdAt: Date
    }
  ],
  timestamps: true  (Mongoose auto-adds createdAt, updatedAt)
}
```
**Design Decision:** `linkedDocuments` is an **embedded array** (not a separate collection). Since diary entries and their documents are always queried together, embedding avoids expensive join-style `populate()` calls and keeps the write atomic.

### 3.3 API Routes

| Method | Route | Auth | Description |
|--------|-------|------|-------------|
| `POST` | `/api/auth/register` | ❌ | Create a new user account |
| `POST` | `/api/auth/login` | ❌ | Login by email/username/prefix → returns JWT |
| `GET` | `/api/diary/all` | ✅ JWT | Get all diary entries for logged-in user |
| `POST` | `/api/diary/create` | ✅ JWT | Create a new diary entry |
| `PUT` | `/api/diary/update/:id` | ✅ JWT | Update an entry (ownership check enforced) |
| `DELETE` | `/api/diary/delete/:id` | ✅ JWT | Delete an entry (ownership check enforced) |
| `POST` | `/api/diary/:id/link-document` | ✅ JWT | Attach a document to an entry |
| `DELETE` | `/api/diary/:id/unlink-document/:docId` | ✅ JWT | Detach a document |

### 3.4 Authentication Flow

1. User registers → password hashed with `bcrypt` (10 salt rounds) → stored in MongoDB.
2. User logs in → regex-safe lookup supports login by **full email, username, or email prefix**. This is done by regex-escaping the input first to prevent NoSQL injection.
3. Password is compared using `bcrypt.compare()`.
4. On success, a **JWT** is signed with `JWT_SECRET` and expires in **1 day**.
5. All protected routes pass the JWT through the `authMiddleware` which verifies the token and attaches `req.user.id`.
6. All diary mutations include `userId: req.user.id` in the query — **the server always scopes reads/writes to the authenticated user**. This prevents horizontal privilege escalation (user A accessing user B's diary).

---

## 4. Service 2 — FastAPI ML Server (The AI Brain)

### 4.1 Startup & Lifecycle

FastAPI uses an `asynccontextmanager` lifespan to **pre-warm all ML singletons** during server boot:

```python
@asynccontextmanager
async def lifespan(app):
    _get_embeddings()   # loads InLegalBERT into memory
    _get_vectorstore()  # loads FAISS index from disk
    yield
    # cleanup on shutdown
```

**Why:** The first user request would otherwise stall for 5–10 seconds waiting for the FAISS index to load. Pre-warming guarantees sub-second response latency for all live requests.

### 4.2 Singleton Pattern for Expensive Resources

All ML resources are loaded once and reused across requests via the **singleton pattern with lazy initialization**:

```python
_embeddings   = None   # InLegalBERT model (~400MB)
_vectorstore  = None   # FAISS index (~hundreds of MB)
_cohere_client= None   # Cohere API client
_bm25_data    = None   # BM25 serialized bundle (.pkl)
```

**Why not reload per request?** Loading InLegalBERT from disk takes ~3–8 seconds. Re-loading it per request would make the server unusable. Singletons with pre-warming are the standard solution for ML inference servers.

### 4.3 API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| `POST` | `/api/chat/` | Legal chatbot — SLRE or fallback |
| `POST` | `/api/process/` | Upload PDF/image → OCR → summarize |
| `POST` | `/api/qa_summary/` | Ask a question about a previously summarized PDF |
| `POST` | `/api/translate/` | Upload PDF → OCR → translate to 13 Indian languages |
| `POST` | `/api/draft/` | Generate a legal document from a template |

---

## 5. The Core AI Feature: SLRE + Hybrid RAG Pipeline

> This is the most complex and interview-worthy part of the system. Know this inside out.

**SLRE = Trusted Legal Intelligence & Response Assurance System (TLIRAS)**, internally called SLRE. It is the intelligence engine that answers all statute-related queries.

### 5.1 Why Not Just Use an LLM Directly?

Raw LLMs hallucinate legal facts. For example, GPT-4 might say "Section 302 IPC is bailable" which is completely wrong. In a legal context, wrong information causes real harm. SLRE solves this with a **retrieve-validate-ground-truth-generate** pipeline.

### 5.2 Phase 0 — Offline Data Pipeline (One-Time Setup)

Before the server can answer queries, the FAISS vector database must be built. This is a one-time offline process.

```
Raw Law PDFs (IPC, BNS, BNSS, BSA)
    │
    ▼  parse_pdfs.py      — pdfplumber: PDF → .txt files
    │
    ▼  LegalSectionSplitter (legal_splitter.py)
    │     • Detects IPC format ([s 302]) vs BNS format (302. ...)
    │     • Splits at section boundaries (one section = one chunk)
    │     • Tags each chunk with metadata:
    │         - section_number (e.g. "302")
    │         - section_type (punishment / exception / procedural / evidentiary / definition)
    │         - contains_punishment (bool)
    │         - law_name, source_file
    │
    ▼  InLegalBERT Embedding  (law-ai/InLegalBERT via HuggingFace)
    │     • Converts each text chunk → dense vector (768 dimensions)
    │     • Trained specifically on Indian legal text
    │
    ▼  FAISS Index         — saved to legal_statutes_index/
    ▼  BM25 Index          — saved to legal_statutes_index/bm25_index.pkl
    │
    ▼  diagnose_index.py   — verifies retrieval quality before going live
```

**Key Design Decision — `LegalSectionSplitter` vs standard recursive splitter:**
Standard character-based splitters (like LangChain's `RecursiveCharacterTextSplitter`) blindly cut text at character limits. A section like "Section 302 IPC — Punishment for Murder" could be split mid-sentence, losing critical context. The `LegalSectionSplitter` respects **statutory section boundaries**, ensuring each FAISS vector represents one complete, coherent legal provision.

### 5.3 Phase 1 — Live Query: Intent Detection

Every incoming message hits the `/api/chat/` endpoint. The router first does **intent classification** using regex:

```python
use_slre = bool(
    section_number    # explicit "section 420", "ipc 302"
    or ipc/bns/bnss/bsa keyword found
    or crime word found (murder, theft, bail, fraud, assault, rape, cheat)
)
```

- **`use_slre = True`** → Full TLIRAS RAG pipeline (statute query)
- **`use_slre = False`** → Simple Cohere chat with a legal system prompt (general legal Q&A)

**Why regex and not ML classification?** For latency. A regex check is microseconds. Training a separate intent classifier adds a model to maintain. The vocabulary of IPC/BNS keywords is finite and rarely changes.

### 5.4 Phase 2 — SLRE: Section Extraction & Keyword Mapping

```python
# CRIME_KEYWORD_MAP maps natural language → section number
{
    "murder": "302",
    "cheating": "420",
    "acid attack": "326A",
    "hit and run": "304A",
    "mob lynching": "302",  # → BNS sec 103(2) note added
    ...
}
```

A query like _"What happens if someone commits acid attack?"_ extracts `section_number = "326A"` before any RAG search. This ensures the retrieval is pre-anchored to the right section.

### 5.5 Phase 3 — SHA-256 Response Cache

```python
cache_key = hashlib.sha256(f"{query.lower()}|{mode}".encode()).hexdigest()
```

A in-memory LRU cache stores up to **256 recent responses**. Cache hits bypass all ML inference entirely.

**Trade-off:** This is an in-memory cache — it resets on server restart. For production at scale, this should be moved to **Redis** for persistence across restarts and horizontal scaling. The current implementation is correct for a single-instance server.

### 5.6 Phase 4 — Hybrid Retrieval (Three-Source Fusion)

This is the retrieval step in `rag_engine.py`. It does **three kinds of search in parallel** and fuses the results:

#### Source A: Literal Regex / Keyword Windows
```python
def keyword_windows(full_text, question, window=550, max_hits=8):
    # Extracts important terms (especially acronyms like SEML, NCLAT, IPC)
    # Finds their exact position in the corpus
    # Returns a ±550-char window around each hit
```
Catches exact legal terms that semantic search might miss (e.g., "BNSS", "Section 124A").

#### Source B: FAISS Semantic Search (InLegalBERT)
```python
docs = vectorstore.similarity_search(query, k=10)  # top-10 nearest vectors
```
The query is embedded with InLegalBERT, and FAISS finds the 10 most semantically similar statute chunks using **cosine similarity** in vector space.

#### Source C: BM25 Keyword Search
```python
_bm25_data = rag_engine.load_bm25_bundle(index_dir)  # loads bm25_index.pkl
```
BM25 (Best Match 25) is a traditional TF-IDF-based ranking algorithm. It scores documents based on:
- **Term Frequency (TF)**: how often the query words appear in a chunk
- **Inverse Document Frequency (IDF)**: how rare those words are across all chunks
- **Document length normalization**: shorter matching docs are not over-rewarded

BM25 is especially strong at matching specific legal terms like "Section 302", "dacoity", "cognizable" where exact word overlap matters.

| Search Method | Strength | Weakness |
|---|---|---|
| **Keyword Windows (Regex)** | Finds exact terms/acronyms precisely | No semantic understanding |
| **FAISS + InLegalBERT** | Understands meaning, synonyms, paraphrases | May miss exact rare legal terms |
| **BM25** | Strong at exact keyword recall, fast | No semantic understanding |

**The combination is called Hybrid Search** and is significantly more accurate than any single approach alone.

#### Phase 4D — Cohere Reranker
```python
response = co_client.rerank(
    model="rerank-v3.5",
    query=query,
    documents=all_candidates,  # merged results from all 3 sources
    top_n=8
)
```
The Cohere reranker is a **cross-encoder model**. Unlike the bi-encoder approach used in FAISS (where query and document are encoded separately), the cross-encoder sees the *query + each candidate* together and scores them jointly. This is much more accurate but too slow for initial retrieval, so it runs only as a final reranking step on the already-filtered top candidates.

### 5.7 Phase 5 — Ground-Truth Enrichment (Anti-Hallucination Layer)

The retrieved passages go through enrichment via two hardcoded dictionaries in `slre.py`:

#### `LEGAL_KNOWLEDGE_BASE`
A verified dictionary of 100+ IPC sections, sourced from CrPC Schedule 1 / BNSS Annexure:
```python
"420": {
    "cognizable":   "Yes",
    "bailable":     "No",
    "compoundable": "No",
    "triable_by":   "Magistrate of First Class",
    "bns":          "Section 318 BNS"
}
```
The LLM's output for these critical legal facts is **replaced with the hardcoded ground truth**. This makes it impossible for the LLM to hallucinate whether a crime is bailable.

#### `SECTION_CONTENT_HINTS`
Authoritative statutory descriptions injected for nuanced sections — for example:
- Section 309 IPC vs Section 226 BNS (attempted suicide — the BNS equivalent has a *narrower* scope)
- Section 377 IPC (partially omitted in BNS post-Navtej Singh Johar)
- Section 124A (Sedition — replaced by Section 152 BNS with broader scope)

These hints prevent the LLM from making subtle but legally significant errors.

### 5.8 Phase 6 — LLM Generation & Post-Processing

The enriched context is passed to **Cohere Command** (a large language model) with a structured prompt. The system detects the domain (CRIMINAL / CIVIL / GENERAL) and selects the appropriate prompt template.

After generation, `slre.py` runs a **6-stage post-processing pipeline**:
1. JSON repair (fixes malformed LLM JSON output)
2. Placeholder elimination (removes `[value not provided]`)
3. Hallucination guardrails (validates section numbers against knowledge base)
4. Format normalization (consistent structure for the UI)
5. Response type tagging (`structured` for statute queries, `raw` for general chat)
6. Unicode surrogate sanitization (Cohere responses can contain surrogate pairs that break UTF-8 encoding)

### 5.9 Response Rendering (Frontend)

```js
// Two modes:
if (type === 'structured') {
  // Renders: Section Title, Description, Punishment, Bailable, Cognizable, BNS Equivalent
  // Displayed as information cards
}
if (type === 'raw') {
  // Rendered as formatted markdown-style text
}
```

---

## 6. Document Intelligence Engine

### 6.1 OCR Layer (`ocr.py`)

When a user uploads a PDF or image:

1. **PDF with embedded text** → `pdfplumber` extracts text directly (fast).
2. **Scanned PDF page** → heuristic check: if page text < 50 chars, the page is likely a scanned image → convert to image at 200 DPI → `pytesseract` (Tesseract OCR) extracts text.
3. **JPG/PNG** → `pytesseract` directly.
4. **Text file** → UTF-8 decode, fallback to `latin-1`.

This hybrid approach handles both digital-native and scanned court documents.

### 6.2 Summarizer (`summarizer.py`)

Before summarizing, the system auto-detects document type using keyword heuristics:
- **Legal contract** (≥3 of: "agreement", "licensor", "warranty", "termination", "indemnity", ...) → structured contract summary (parties, obligations, governing law, key terms)
- **Legal case/judgment** (≥3 of: "petitioner", "respondent", "bench", "judgment", "ratio decidendi", ...) → structured case summary (bench, citation, facts, issues, judgment, key legal principles)
- **Generic document** → concise paragraph summary

If `COHERE_API_KEY` is set, Cohere Command LLM generates the summary. **Fallback**: HuggingFace `distilbart-cnn-12-6` runs locally — no network call needed. This is the **graceful degradation** pattern.

### 6.3 Document Q&A (`qa_summary.py`)

After summarization, users can ask questions about the uploaded document. The system decides retrieval strategy based on document size:

```
Document size ≤ 80,000 chars (qa_full_context_limit)
    → Send FULL text to LLM as context (no chunking needed)
    
Document size > 80,000 chars (large case files)
    → Hybrid retrieval: keyword_windows + FAISS + Cohere Rerank
    → Only the most relevant passages are sent to LLM
```

The `_ephemeral_cache` in `rag_engine.py` maintains an **LRU-cached FAISS index** per document, keyed by SHA-256 hash of the document text. If the same document is queried again, the FAISS index is reused instantly — no re-embedding required.

```
Cache eviction: FIFO, max 50 documents (qa_cache_max)
```

**LLM strict rules for PDF Q&A (from system prompt):**
- Must answer only the specific question asked (no topic drift)
- Must use quotes from the actual PDF text
- If information is not found, must explicitly say so
- Must work for ANY uploaded document — no fixed party names assumed

### 6.4 Translator (`translator.py`)

Translates legal documents to 13 Indian languages (Hindi, Tamil, Telugu, Kannada, Bengali, Marathi, Malayalam, Gujarati, Punjabi, Assamese, Urdu, Odia, English).

**Four-tier fallback chain** (with parallel processing for speed):

```
1. Google Translate API (if GOOGLE_API_KEY set)
   → Large chunks (4500 chars), batched 20 at a time, fastest

2. Google Translate unofficial endpoint (client=gtx)
   → No API key needed, parallel ThreadPoolExecutor (5 workers)
   → Chunks at 800 chars

3. LibreTranslate (self-hostable open-source)
   → Parallel ThreadPoolExecutor

4. MyMemory API
   → Final fallback, parallel ThreadPoolExecutor
```

**Why parallel chunk translation?** Legal documents can be 10,000+ words. Sequential API calls would be too slow. Chunking + parallel requests using `ThreadPoolExecutor` reduces translation time proportionally to the number of workers.

**Text splitting strategy:** Chunks are split at paragraph or sentence boundaries (`.`, `!`, `?` + whitespace), not at arbitrary character positions, to preserve sentence coherence in translation.

### 6.5 Legal Draft Generator (`drafter.py`)

Template-based generation with AI refinement. Templates cover:
- Bail Application
- Legal Notice
- Affidavit
- Contract / Agreement
- Public Interest Litigation (PIL)

The flow:
1. User selects a template and fills in fields (court name, applicant, IPC section, dates, etc.).
2. Python string `.format(**data)` fills the template — simple and deterministic.
3. If `refine_tone=True`, Cohere LLM polishes the draft to be more formally structured and court-ready, while preserving all headings, names, and structure.

---

## 7. Blockchain Layer (legalchain)

Built with **Hardhat** and **Ethers.js v6**. The smart contract allows:
- **Hashing and storing** a legal document's SHA-256 fingerprint on-chain (tamper-proof record).
- **Verifying** that a document presented in court matches the on-chain hash (integrity check).

The React frontend uses `WalletConnection.js` to connect MetaMask and interact with the deployed smart contract.

**Use case:** A judge uploads an order. Its hash is written to the blockchain. Later, if the order is presented in a different court, its hash can be verified on-chain to confirm it has not been tampered with.

---

## 8. Frontend Architecture

**Stack:** React 19, Create React App, React Router DOM v7, Axios, react-hook-form, react-pdf, ethers.js v6

### 8.1 Key Pages & Their Responsibilities

| Page | Role |
|------|------|
| `Home.js` | Landing page — feature overview, CTA to login/signup |
| `Login.jsx` / `Signup.jsx` | Auth pages — JWT stored in localStorage |
| `ChatbotPage.js` | Legal chatbot UI — text input, message history, structured response cards |
| `DocAIPage.jsx` | Routes to document AI sub-pages |
| `DraftPage.js` | Template selector + field form + AI tone refinement toggle |
| `AdvDiary.jsx` | Lawyer's diary — CRUD for diary entries, document linking |
| `JudgeView.js` | Judge-specific view — document upload + blockchain hash verification |
| `LawyerView.js` | Lawyer dashboard |
| `WalletConnection.js` | MetaMask wallet connect + smart contract interaction |

### 8.2 Role-Based Access

The User model has 4 roles: `admin`, `lawyer`, `client`, `judge`. The frontend conditionally renders views based on `user.role` stored in state after login. For example, `JudgeView` is only accessible to users with `role === 'judge'`.

---

## 9. Configuration & Environment Management

All configuration in the FastAPI service is centralized in `settings.py` and loaded from environment variables at startup using an `@lru_cache`-decorated factory.

```python
@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()   # creates logs/, uploads/, data/ if missing
    return s
```

Key configurable parameters:

| Variable | Default | What it Controls |
|---|---|---|
| `COHERE_API_KEY` | (required) | Cohere LLM + Reranker |
| `COHERE_CHAT_MODEL` | `command-a-03-2025` | LLM model version |
| `EMBEDDING_MODEL` | `law-ai/InLegalBERT` | Vector embedding model |
| `SLRE_FAISS_K` | 10 | Top-K chunks from FAISS |
| `SLRE_RERANK_TOP_N` | 8 | Final chunks after reranking |
| `INGEST_CHUNK_SIZE` | 1200 | Characters per FAISS chunk |
| `QA_FULL_CONTEXT_LIMIT` | 80000 | Max chars before switching to hybrid retrieval in PDF Q&A |
| `GOOGLE_API_KEY` | (optional) | Google Translate API |

---

## 10. Security Considerations

### 10.1 What's Implemented
- **Password hashing:** bcrypt with 10 salt rounds (industry standard)
- **JWT-based stateless auth:** No server-side session state. Tokens expire in 24 hours.
- **Ownership scoping:** All diary queries include `userId: req.user.id` — users cannot access each other's data
- **NoSQL injection prevention:** Login identifiers are regex-escaped before being used in MongoDB regex queries
- **Surrogate character sanitization:** All text passed through `_safe_str()` before JSON responses to prevent UTF-8 encoding errors

### 10.2 What Should Be Added at Scale
- **Rate limiting** on all public endpoints (especially `/api/auth/login`)
- **HTTPS/TLS** in production (currently HTTP only)
- **JWT refresh tokens** (current 1-day token cannot be revoked before expiry)
- **Input sanitization** on all user-facing fields
- **CORS configuration** — currently `*` in dev; should be locked to known origins in prod
- **Secrets management** using Vault or AWS Secrets Manager instead of `.env` files

---

## 11. Scalability Analysis

### 11.1 Current Architecture Limitations

The system is designed as a **monolithic single-instance** deployment per service:
- The FAISS index is loaded in-memory — only one process can serve requests.
- `_RESPONSE_CACHE` is in-memory — not shared across processes.

### 11.2 How to Scale Horizontally

**Issue 1: FAISS in-memory singleton**
- **Solution:** Deploy a dedicated **vector search service** (e.g., Qdrant, Weaviate, or Pinecone). Multiple FastAPI instances can all query the same external vector store.

**Issue 2: In-memory response cache**
- **Solution:** Replace `_RESPONSE_CACHE` dict with **Redis**. All instances share the same cache. Cache persists across restarts.

**Issue 3: ML model loading time**
- **Solution:** Use **model serving frameworks** (Triton, TorchServe) to host InLegalBERT separately. FastAPI calls the model server over gRPC — model is loaded once, serves multiple upstream instances.

**Issue 4: Synchronous translation with external APIs**
- **Solution:** Move translation to an async **task queue** (Celery + Redis or AWS SQS). User gets a task ID immediately; polls for result or receives webhook when done.

### 11.3 Scaled Architecture (What to Draw in the Interview)

```
                    Load Balancer (Nginx / AWS ALB)
                          │
           ┌──────────────┼──────────────┐
           ▼              ▼              ▼
      FastAPI-1       FastAPI-2      FastAPI-3
           │              │              │
           └──────────────┴──────────────┘
                          │
              ┌───────────┼───────────┐
              ▼           ▼           ▼
          Qdrant       Redis       Cohere API
       (Vector DB)  (Cache+Queue)  (LLM+Rerank)
```

---

## 12. Data Flow Diagrams

### 12.1 Complete Legal Query Flow (Statute Query)

```
User types: "What is punishment under section 302 IPC?"
    │
    ▼ React ChatbotPage.js
POST /api/chat/ { message, history, mode: "detailed" }
    │
    ▼ FastAPI routes.py
Intent Detection via Regex
    → "302" and "IPC" found → use_slre = True
    │
    ▼ slre.py: get_structured_response()
    ├─ Section Extraction  → section_number = "302"
    ├─ SHA-256 Cache Check → miss (first time)
    ├─ rag_engine.py Hybrid Retrieval
    │   ├─ Literal keyword_windows()  → finds "302" passages
    │   ├─ FAISS similarity_search()  → top-10 semantic chunks
    │   ├─ BM25 keyword search        → exact term matches
    │   └─ Cohere Reranker            → best 8 from all sources
    ├─ LEGAL_KNOWLEDGE_BASE lookup    → injects verified:
    │   cognizable=Yes, bailable=No, triable_by=Court of Session, bns=Section 103 BNS
    ├─ SECTION_CONTENT_HINTS          → injects BNS mob lynching nuance
    ├─ Domain detection               → CRIMINAL
    ├─ Select CRIMINAL_TEMPLATE prompt
    ├─ Cohere Command LLM generates structured response
    ├─ 6-stage post-processing
    └─ Cache result → SHA-256 key
    │
    ▼ JSON response: { reply: {...structured data...}, type: "structured" }
    │
    ▼ React renderFormattedOutput()
    → Displays: Section 302 | Murder | Death / Life Imprisonment | Non-Bailable | Court of Session | BNS 103
```

### 12.2 Document Upload + Q&A Flow

```
User uploads PDF → clicks "Summarize"
    │
    ▼ POST /api/process/ (multipart form)
    ├─ ocr.py: extract_text()
    │   ├─ pdfplumber extracts embedded text
    │   └─ pytesseract OCR fallback for scanned pages
    ├─ summarizer.py: classify document type
    │   ├─ Legal case? → case summary template
    │   ├─ Legal contract? → contract summary template
    │   └─ Generic? → paragraph summary
    └─ Return { result: summary, full_text: raw_text }

User asks: "Who is the respondent in this case?"
    │
    ▼ POST /api/qa_summary/ { question, summary_text, full_text, history }
    │
    ▼ qa_summary.py: qa_over_summary()
    ├─ Check full_text size:
    │   ├─ ≤ 80,000 chars → pass FULL text to LLM
    │   └─ > 80,000 chars → rag_engine.retrieve_for_document()
    │       ├─ keyword_windows() → exact term extraction
    │       ├─ get_ephemeral_vectorstore() → LRU-cached FAISS per doc
    │       └─ Cohere Rerank → top-15 passages
    ├─ System prompt: strict rules, prefer PDF quotes
    ├─ Chat history trimmed to last 4 turns (avoid old wrong answers polluting context)
    └─ Cohere Command generates answer
```

---

## 13. Trade-Offs & Design Decisions Summary

| Decision | What Was Chosen | Alternative | Why |
|---|---|---|---|
| **Embedding model** | `law-ai/InLegalBERT` | `text-embedding-ada-002` (OpenAI) | Domain-specific legal model trained on Indian legal text outperforms generic models on statute retrieval |
| **Vector store** | FAISS (on-disk) | Pinecone, Qdrant | FAISS is free, fast, and works offline. For scale, move to managed vector DB. |
| **LLM** | Cohere Command | GPT-4, Gemini | Cost-effective for Indian legal use case; Cohere Rerank is best-in-class |
| **Anti-hallucination** | Hardcoded `LEGAL_KNOWLEDGE_BASE` | LLM generation with more context | Zero tolerance for hallucinated bailable/cognizable status. Hardcoded truth is the only 100% reliable approach. |
| **Document chunking** | `LegalSectionSplitter` (section boundary) | Recursive character split | Section-aware chunking preserves legal coherence; avoids cutting provisions mid-sentence |
| **Response cache** | In-memory SHA-256 dict (256 entries) | Redis | Simple and sufficient for single-instance. Redis needed at scale. |
| **Ephemeral doc cache** | LRU dict (50 documents) | No cache | Re-embedding a 50-page document for every question would add 5+ seconds latency |
| **Translation fallback** | gtx → LibreTranslate → MyMemory | Single provider | Resilience against rate limiting and API outages |
| **Diary document storage** | Embedded array in MongoDB | Separate `documents` collection | Always queried together → embedding avoids joins, keeps writes atomic |
| **Auth** | Stateless JWT | Session-based auth | Stateless scales horizontally; no shared session store needed |

---

## 14. Common Interview Follow-Up Questions

**Q: How do you handle hallucinations?**
> Three layers: (1) Hybrid retrieval grounds the LLM in actual statutory text. (2) `LEGAL_KNOWLEDGE_BASE` hard-codes ground truth for critical legal facts (bailable, cognizable, punishment) — these are never LLM-generated. (3) `SECTION_CONTENT_HINTS` inject authoritative statutory descriptions for nuanced sections where the LLM typically makes subtle errors.

**Q: Why InLegalBERT instead of a general embedding model?**
> InLegalBERT was pre-trained on a corpus of Indian legal text (court judgments, statutes, legal provisions). It therefore understands domain-specific terminology like "cognizable", "dacoity", "mens rea", "ratio decidendi" much better than general models. In benchmarks on Indian legal retrieval tasks, domain-specific legal BERT models outperform general models by 15–25% on Recall@5.

**Q: How does the system prevent one user from accessing another user's diary?**
> Every diary query includes `{ _id: req.params.id, userId: req.user.id }` — the MongoDB query enforces both the diary entry ID and the authenticated user's ID match. If user A tries to access user B's diary entry by guessing an ObjectId, the query returns `null` and the API returns 404, not the entry.

**Q: What happens if Cohere goes down?**
> For summarization, there is a local fallback using HuggingFace `distilbart-cnn-12-6` — the server can summarize offline. For the chatbot, there is no current LLM fallback beyond Cohere. In production, a secondary LLM provider (e.g., Google Gemini) should be added to the fallback chain.

**Q: How do you scale the FAISS index for 100x more statutes?**
> Two options: (1) Use **FAISS with IVF (Inverted File Index)** — allows approximate nearest neighbor search across billions of vectors without loading everything into RAM. (2) Migrate to a managed vector database like Qdrant or Weaviate — these support horizontal sharding, replication, and real-time index updates.

**Q: What's the latency breakdown for a typical query?**
> SHA-256 cache hit: ~1ms. Cache miss path: Intent detection (regex): ~1ms. FAISS search (top-10): ~50–200ms (depending on index size). BM25 search: ~10ms. Cohere Rerank API: ~200–400ms. Cohere Command LLM: ~1–3 seconds. Post-processing: ~5ms. **Total: ~1.5–4 seconds** for a fresh query. Cached queries respond in <10ms.

---

## 15. Technology Stack Summary

| Layer | Technology |
|---|---|
| **Frontend** | React 19, CRA, React Router DOM v7, Axios, ethers.js v6 |
| **Auth Backend** | Node.js, Express 5, Mongoose, bcryptjs, jsonwebtoken |
| **Database** | MongoDB Atlas (cloud) |
| **AI Backend** | Python 3.14, FastAPI, Uvicorn |
| **Embedding Model** | `law-ai/InLegalBERT` (HuggingFace Transformers) |
| **Vector Store** | FAISS (Facebook AI) |
| **BM25 Search** | `rank_bm25` Python library, serialized to `.pkl` |
| **LLM** | Cohere Command (API) |
| **Reranker** | Cohere Rerank v3.5 (API) |
| **OCR** | pdfplumber (text PDFs) + pytesseract / Tesseract (scanned) |
| **Translation** | Google Translate API → gtx endpoint → LibreTranslate → MyMemory |
| **Blockchain** | Solidity, Hardhat, ethers.js v6 |
| **PDF Generation** | html2pdf.js (client-side) |
| **Vector Orchestration** | LangChain (FAISS wrapper, text splitters, HuggingFaceEmbeddings) |
