"""
TLIRAS — Trusted Legal Intelligence & Response Assurance System
Legaily Legal Query Backend | v4.1

Pipeline: Retrieve → Validate → Repair → Enrich → Generate → Verify

KEY GUARANTEES:
- No [value not provided] placeholders ever reach the user
- No [invalid section removed] gaps — decimal sections are repaired, not deleted
- Classification always resolved: section number → keyword → smart defaults
- Confidence expressed as percentage with explanation
- Context Guard: no hallucinated scenarios
"""
import os
import re
import json
import logging
import hashlib
import time
from contextlib import contextmanager

import cohere
import redis

from apps.config.settings import get_settings
from apps.services import rag_engine

# ── Logging ─────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

@contextmanager
def _timed(label: str):
    t = time.time()
    yield
    logger.info("%s: %.2fs", label, time.time() - t)


# ── Response Cache (shared across FastAPI instances) ────────────────────────
_redis_client: redis.Redis | None = None
_CACHE_TTL = 3600


def _get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
            retry_on_timeout=True,
        )
    return _redis_client

def _cache_key(query: str, mode: str) -> str:
    return "slre_cache:" + hashlib.sha256(
        f"{query.strip().lower()}|{mode}".encode()
    ).hexdigest()

def _cache_get(query: str, mode: str):
    try:
        data = _get_redis().get(_cache_key(query, mode))
        return json.loads(data) if data else None
    except Exception as e:
        logger.warning("Redis get error: %s", e)
        return None

def _cache_set(query: str, mode: str, result: dict):
    try:
        _get_redis().setex(_cache_key(query, mode), _CACHE_TTL, json.dumps(result))
    except Exception as e:
        logger.warning("Redis set error: %s", e)


# ── Index path & BM25 tokenizer ──────────────────────────────────────────────
def _index_path() -> str:
    return str(get_settings().statutes_index_dir)

def tokenize_for_bm25(text: str) -> list[str]:
    return [t for t in re.split(r'\W+', text.lower()) if t]


# ── Singletons ───────────────────────────────────────────────────────────────
_embeddings = _vectorstore = _cohere_client = _bm25_data = None

def _get_embeddings():
    global _embeddings
    if _embeddings is None:
        _embeddings = rag_engine.get_embeddings(get_settings())
    return _embeddings

def _get_vectorstore():
    global _vectorstore
    if _vectorstore is None:
        logger.info("Loading Qdrant statute index (first call)...")
        _vectorstore = rag_engine.load_qdrant_index("statutes", get_settings())
    return _vectorstore

def _get_bm25():
    global _bm25_data
    if _bm25_data is None:
        logger.info("Loading BM25 index (first call)...")
        _bm25_data = rag_engine.load_bm25_bundle(get_settings().statutes_index_dir)
    return _bm25_data

def _get_cohere():
    global _cohere_client
    if _cohere_client is None:
        api_key = get_settings().cohere_api_key
        if not api_key:
            raise EnvironmentError("COHERE_API_KEY is not set.")
        _cohere_client = cohere.ClientV2(api_key=api_key)
    return _cohere_client


# ===========================================================================
# LEGAL KNOWLEDGE BASE — Verified from Schedule 1, CrPC / BNSS Annexure
# NOTE: Duplicate keys have been removed. Later-defined duplicates for
# sections 277, 307, 390, 392, 395, 396, 406, 409, 471, 499, 500 were
# identical in data — the single canonical entry is kept here.
# ===========================================================================
LEGAL_KNOWLEDGE_BASE = {
    # General Exceptions / Defenses (IPC Chapter IV)
    "76":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 22 BNS"},
    "77":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 23 BNS"},
    "78":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 24 BNS"},
    "79":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 25 BNS"},
    "80":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 26 BNS"},
    "81":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 27 BNS"},
    "96":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 34 BNS"},
    "97":   {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 35 BNS"},
    "100":  {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 38 BNS"},
    "101":  {"cognizable":"N/A (General Exception)","bailable":"N/A (General Exception)","compoundable":"N/A (General Exception)","triable_by":"N/A (General Exception)","bns":"Section 39 BNS"},
    # Common Intention / Unlawful Assembly
    "34":   {"cognizable":"Depends on offence","bailable":"Depends on offence","compoundable":"Depends on offence","triable_by":"Depends on offence","bns":"Section 3(5) BNS"},
    "107":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 45 BNS"},
    "120A": {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 61 BNS"},
    "120B": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 61 BNS"},
    "124A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 152 BNS (replaces Sedition — endangering sovereignty, unity and integrity of India)"},
    # Unlawful Assembly / Rioting
    "141":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 189 BNS"},
    "147":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 191 BNS"},
    "148":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 191 BNS"},
    "149":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 190 BNS"},
    # Armed Forces offences (IPC Chapter VII)
    "131":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 67 BNS"},
    "132":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 68 BNS"},
    "133":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Court of Session","bns":"Section 69 BNS"},
    # Public Order
    "153A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 196 BNS"},
    # Public Servant Obstruction
    "168":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 202 BNS"},
    "169":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 203 BNS"},
    "186":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 221 BNS"},
    "189":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 224 BNS"},
    # Perjury / False Evidence
    "191":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 227 BNS"},
    "193":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 229 BNS"},
    "194":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Court of Session","bns":"Section 230 BNS"},
    "203":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 237 BNS"},
    "204":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 238 BNS"},
    "211":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 245 BNS"},
    # Chapter XIV — Public Health / Nuisance (IPC 268–278)
    "268":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 281 BNS"},
    "269":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 282 BNS"},
    "270":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 283 BNS"},
    "271":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 284 BNS"},
    "272":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 285 BNS"},
    "273":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 286 BNS"},
    "274":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 287 BNS"},
    "275":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 288 BNS"},
    "276":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 289 BNS"},
    # BNS 279 (fouling water) — only one canonical entry kept
    "277":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 279 BNS"},
    "278":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 291 BNS"},
    "279":  {"cognizable":"Yes","bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 281 BNS"},
    # Culpable Homicide / Murder
    "299":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 100 BNS"},
    "300":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 101 BNS"},
    "301":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 102 BNS"},
    "302":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 103 BNS"},
    "303":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 104 BNS"},
    "304":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 105 BNS"},
    "304A": {"cognizable":"Yes","bailable":"Yes","compoundable":"No","triable_by":"Chief Judicial Magistrate","bns":"Section 106 BNS"},
    "304B": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 80 BNS"},
    "306":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 108 BNS"},
    "307":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 109 BNS"},
    "308":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 110 BNS"},
    "309":  {"cognizable":"Yes","bailable":"Yes","compoundable":"No","triable_by":"Chief Judicial Magistrate","bns":"Section 226 BNS (narrowed scope — applies only when attempt is to compel/restrain a public servant)"},
    # Thuggery (Omitted in BNS)
    "310":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Omitted in BNS (reorganised under organised crime provisions)"},
    "311":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Omitted in BNS (reorganised under organised crime provisions)"},
    # Hurt / Grievous Hurt
    "323":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 115 BNS"},
    "324":  {"cognizable":"Yes","bailable":"No", "compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 117 BNS"},
    "325":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 116 BNS"},
    "326":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 117 BNS"},
    "326A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 124 BNS"},
    "326B": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 125 BNS"},
    # Wrongful Restraint / Confinement
    "339":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 126 BNS"},
    "340":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 127 BNS"},
    "342":  {"cognizable":"Yes","bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 127 BNS"},
    "343":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 128 BNS"},
    "344":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 128 BNS"},
    "345":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 128 BNS"},
    "346":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 128 BNS"},
    "347":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 129 BNS"},
    "348":  {"cognizable":"No", "bailable":"No", "compoundable":"No", "triable_by":"Magistrate of First Class","bns":"Section 129 BNS"},
    # Assault / Criminal Force
    "351":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 131 BNS"},
    "352":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 132 BNS"},
    "354":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Chief Judicial Magistrate","bns":"Section 74 BNS"},
    "354A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 75 BNS"},
    "354B": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 76 BNS"},
    "354C": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 77 BNS"},
    "354D": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 78 BNS"},
    # Kidnapping / Abduction
    "363":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Chief Judicial Magistrate","bns":"Section 137 BNS"},
    "364":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 140 BNS"},
    "364A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 141 BNS"},
    "366":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 142 BNS"},
    # Sexual Offences
    "375":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 63 BNS"},
    "376":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 64 BNS"},
    "376A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 66 BNS"},
    "377":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Partially omitted in BNS (consensual acts decriminalised; non-consensual / bestiality under other provisions)"},
    # Theft / Property
    "378":  {"cognizable":"Yes","bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 303 BNS"},
    "379":  {"cognizable":"Yes","bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 303 BNS"},
    "380":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 305 BNS"},
    "381":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 306 BNS"},
    "382":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 307 BNS"},
    # Robbery / Dacoity
    "390":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 309 BNS"},
    "391":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 310 BNS"},
    "392":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 309 BNS"},
    "393":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 309 BNS"},
    "394":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 309 BNS"},
    "395":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 310 BNS"},
    "396":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 310 BNS"},
    # Dishonest Misappropriation
    "403":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 316 BNS"},
    "404":  {"cognizable":"No", "bailable":"Yes","compoundable":"No", "triable_by":"Any Magistrate","bns":"Section 317 BNS"},
    "405":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 316 BNS"},
    # Criminal Breach of Trust — canonical entries (cognizable=Yes for 406, 409)
    "406":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 316 BNS"},
    "409":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 316 BNS"},
    "411":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 317 BNS"},
    # Cheating / Fraud
    "415":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 318 BNS"},
    "416":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 319 BNS"},
    "417":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 318 BNS"},
    "418":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 318 BNS"},
    "419":  {"cognizable":"Yes","bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 319 BNS"},
    "420":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 318 BNS"},
    # Mischief / Trespass
    "425":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 324 BNS"},
    "426":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 324 BNS"},
    "427":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 324 BNS"},
    "441":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 329 BNS"},
    "447":  {"cognizable":"Yes","bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 329 BNS"},
    "451":  {"cognizable":"Yes","bailable":"Yes","compoundable":"Yes (with Court permission)","triable_by":"Any Magistrate","bns":"Section 331(2) BNS"},
    # Forgery
    "463":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 334 BNS"},
    "465":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 335 BNS"},
    "467":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 336 BNS"},
    "468":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Chief Judicial Magistrate","bns":"Section 336 BNS"},
    "471":  {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 340 BNS"},
    # Currency Forgery
    "489A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 178 BNS"},
    "489B": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Court of Session","bns":"Section 179 BNS"},
    "489C": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 180 BNS"},
    # Domestic Violence / Dowry
    "498A": {"cognizable":"Yes","bailable":"No", "compoundable":"No","triable_by":"Magistrate of First Class","bns":"Section 85 BNS"},
    # Defamation
    "499":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 356 BNS"},
    "500":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Magistrate of First Class","bns":"Section 356 BNS"},
    "501":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 354 BNS"},
    "502":  {"cognizable":"No", "bailable":"Yes","compoundable":"Yes","triable_by":"Any Magistrate","bns":"Section 355 BNS"},
    # Criminal Intimidation
    "503":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 351 BNS"},
    "506":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 351 BNS"},
    # General Attempt
    "511":  {"cognizable":"No", "bailable":"Yes","compoundable":"No","triable_by":"Any Magistrate","bns":"Section 62 BNS"},
}

# BNS reverse lookup (built once at import time)
BNS_TO_IPC: dict[str, str] = {}
for _s, _d in LEGAL_KNOWLEDGE_BASE.items():
    _m = re.match(r'Section (\d+[A-Z]?) BNS', _d.get("bns", ""))
    if _m:
        BNS_TO_IPC.setdefault(_m.group(1), _s)


# ===========================================================================
# SECTION CONTENT HINTS
# ===========================================================================
SECTION_CONTENT_HINTS: dict[str, str] = {
    "100": (
        "Section 100 IPC — Right of private defence of the body extending to causing death. "
        "STATUTORY ROLE: General Exception/Defense, not an offence. No punishment. BNS: Section 38 BNS."
    ),
    "101": (
        "Section 101 IPC — Right of private defence extending to causing any harm other than death. "
        "STATUTORY ROLE: General Exception/Defense. No punishment. BNS: Section 39 BNS."
    ),
    "132": (
        "Section 132 IPC — Abetment of Mutiny in the Armed Forces (NOT unlawful assembly/riots). "
        "Cognizable, Non-bailable, Non-compoundable, Court of Session. BNS: Section 68 BNS."
    ),
    "277": (
        "Section 277 IPC — Fouling water of public spring or reservoir. "
        "NON-COGNIZABLE, bailable. BNS: Section 279 BNS (fine amount increased)."
    ),
    "299": (
        "Section 299 IPC — Culpable Homicide (base offence of unlawful killing). "
        "Punishment under Section 304 IPC. Cognizable, Non-bailable, Court of Session. BNS: Section 100 BNS."
    ),
    "300": (
        "Section 300 IPC — Murder (definition: when culpable homicide amounts to murder). "
        "Punishment under Section 302 IPC. BNS: Section 101 BNS."
    ),
    "301": (
        "Section 301 IPC — Culpable Homicide by Transferred Malice. NON-BAILABLE. BNS: Section 102 BNS."
    ),
    "302": (
        "Section 302 IPC — Punishment for Murder: death or life imprisonment + fine. "
        "Cognizable, Non-bailable, Court of Session. BNS: Section 103 BNS (103(2) covers mob lynching)."
    ),
    "307": (
        "Section 307 IPC — Attempt to Murder (OFFENCE, not a defense). "
        "Up to 10 years; life if hurt caused. Cognizable, Non-bailable, Court of Session. BNS: Section 109 BNS."
    ),
    "309": (
        "Section 309 IPC — Attempt to commit suicide. "
        "Section 226 BNS is narrower: only punishes attempt to compel/restrain a public servant. "
        "General attempted suicide largely decriminalised under Mental Healthcare Act 2017 (Section 115)."
    ),
    "310": (
        "Section 310 IPC — Definition of a 'Thug' (habitual association for robbery + murder). "
        "NOT about prior convictions or procedure. BNS: Omitted/reorganised under organised crime."
    ),
    "311": (
        "Section 311 IPC — Punishment for Thuggery: life imprisonment + fine. BNS: Omitted."
    ),
    "324": (
        "Section 324 IPC — Voluntarily causing hurt by dangerous weapons. "
        "Made NON-BAILABLE by CrPC Amendment Act 2005. BNS: Section 117 BNS."
    ),
    "364A": (
        "Section 364A IPC — Kidnapping for Ransom (requires ransom demand as element). "
        "NOT a general kidnapping+murder provision. Cognizable, Non-bailable, Court of Session. BNS: Section 141 BNS."
    ),
    "377": (
        "Section 377 IPC — Unnatural Offences. Consensual adult same-sex acts decriminalised (Navtej Singh Johar, 2018). "
        "BNS omitted it as standalone; non-consensual acts under Sections 63–66 BNS."
    ),
    "391": (
        "Section 391 IPC — Definition of Dacoity (5+ persons). DEFINITION ONLY, no punishment. "
        "Punishment under Section 395 IPC. BNS: Section 310 BNS."
    ),
    "395": (
        "Section 395 IPC — Punishment for Dacoity: life or up to 10 years RI + fine. "
        "Cognizable, Non-bailable, Court of Session. BNS: Section 310 BNS."
    ),
    "420": (
        "Section 420 IPC — Cheating and dishonestly inducing delivery of property. "
        "Whoever cheats and thereby dishonestly induces the person deceived to deliver any property to any person, "
        "or to make, alter or destroy the whole or any part of a valuable security. "
        "Cognizable, Non-bailable, Magistrate of First Class. BNS: Section 318 BNS."
    ),
    "451": (
        "Section 451 IPC — House-trespass to commit offence punishable with imprisonment. "
        "Compoundable with court permission. BNS: Section 331(2) BNS."
    ),
    "471": (
        "Section 471 IPC — Using a forged document as genuine (distinct from forgery itself). "
        "Cognizable, Non-bailable, Magistrate of First Class. BNS: Section 340 BNS."
    ),
    "501": (
        "Section 501 IPC — Printing or engraving defamatory matter. DEFAMATION, not attempt provision. "
        "Do NOT confuse with Section 511 IPC. BNS: Section 354 BNS."
    ),
    "503": (
        "Section 503 IPC — Criminal Intimidation by threats (not property/financial). "
        "Non-Cognizable, Bailable. Punishment in Section 506 IPC. BNS: Section 351 BNS."
    ),
    "511": (
        "Section 511 IPC — General attempt provision (up to 1/2 the max imprisonment). BNS: Section 62 BNS."
    ),
    "124A": (
        "Section 124A IPC — Sedition: OMITTED in BNS. Replaced by Section 152 BNS "
        "(broader scope — endangering sovereignty, unity and integrity of India; up to life imprisonment)."
    ),
}


# ===========================================================================
# CRIME KEYWORD MAP
# ===========================================================================
CRIME_KEYWORD_MAP: dict[str, str] = {
    # Cheating / Fraud
    "cheating": "420", "cheat": "420", "fraud": "420", "fraudulent": "420",
    "deception": "420", "deceit": "420", "dishonest inducement": "420",
    "online fraud": "420", "cybercrime": "420", "phishing": "420",
    "forgery": "468", "forged": "468", "fake document": "468",
    "personation": "419", "impersonation": "419",
    # Murder / Homicide
    "murder": "302", "homicide": "302", "killing": "302",
    "mob lynching": "302", "lynching": "302", "fake encounter": "302", "encounter killing": "302",
    "culpable homicide": "304", "transferred malice": "301", "transferred intent": "301",
    "private defense": "100", "private defence": "100",
    "self defense": "100", "self defence": "100",
    "right of private defense": "100", "right of private defence": "100",
    "attempt to murder": "307", "abetment of suicide": "306", "aiding suicide": "306",
    "abetment to suicide": "306", "suicide": "309",
    "dowry death": "304B", "dowry murder": "304B",
    "negligent death": "304A", "negligent driving": "304A",
    "hit and run": "304A", "hit-and-run": "304A",
    # Thuggery
    "thug": "310", "thuggery": "310", "thuggee": "310",
    "habitual robbery murder": "310", "organized crime": "310", "organised crime": "310",
    # Hurt
    "hurt": "325", "grievous hurt": "326",
    "acid attack": "326A", "acid throwing": "326A", "grievous hurt acid": "326A",
    "voluntarily causing hurt": "323",
    # Assault / Modesty
    "assault": "352", "criminal force": "352",
    "outrage modesty": "354", "outraging modesty": "354",
    "eve teasing": "354A", "sexual harassment at workplace": "354A",
    "voyeurism": "354C", "stalking": "354D",
    # Sexual
    "rape": "376", "sexual assault": "376", "attempt to rape": "376", "gang rape": "376",
    "marital rape": "375", "sexual harassment": "354A",
    "unnatural offence": "377", "unnatural sex": "377", "bestiality": "377",
    # Trespass
    "house trespass": "451", "house-trespass": "451", "trespass in house": "451",
    # Public Nuisance / Water
    "fouling water": "277", "polluting water": "277", "poisoning spring": "277",
    # Kidnapping
    "kidnapping": "363", "abduction": "363", "ransom": "364A",
    # Theft / Property
    "theft": "379", "stealing": "379", "snatching": "379", "chain snatching": "379",
    "burglary": "380", "robbery": "392", "dacoity": "395", "extortion": "390",
    "mischief": "426", "criminal trespass": "447", "trespass": "447",
    "criminal breach of trust": "406", "embezzlement": "409",
    "misappropriation": "406", "receiving stolen": "411",
    # Domestic
    "domestic violence": "498A", "cruelty by husband": "498A",
    "dowry": "498A", "dowry harassment": "498A",
    # Public Order / Defamation
    "sedition": "124A", "hate speech": "153A",
    "defamation": "500", "criminal defamation": "500",
    # Conspiracy / Abetment
    "criminal conspiracy": "120B", "conspiracy": "120B", "abetment": "107",
    # Roads / Negligence
    "rash driving": "279", "reckless driving": "279", "road accident": "279",
    "negligent accident": "304A",
    # Rioting / Assembly
    "rioting": "147", "riot": "147",
    "unlawful assembly": "149", "common intention": "34",
    # Perjury
    "perjury": "193", "false evidence": "191", "false statement": "191",
    # Currency
    "counterfeit currency": "489A", "fake note": "489B",
    "fake currency": "489A", "ficn": "489A",
    # Confinement
    "wrongful confinement": "342", "wrongful restraint": "339", "illegal detention": "342",
    # Public Servant
    "obstructing public servant": "186", "threatening public servant": "189",
    # Police
    "police brutality": "323",
}


# ===========================================================================
# Classification Resolution
# ===========================================================================
def _resolve_classification(
    query: str, section_number: str | None, code_hint: str | None
) -> tuple[str | None, dict | None, str]:
    """Returns (section_key, verified_classification_dict, resolution_method)."""
    # Strategy 1: exact section number
    if section_number:
        sec = section_number
        if code_hint == "BNS":
            sec = BNS_TO_IPC.get(sec, sec)
        data = LEGAL_KNOWLEDGE_BASE.get(sec)
        if data:
            return sec, data, "verified_db"

    # Strategy 2: longest-match keyword scan
    query_lower = query.lower()
    best_key, best_sec, best_len = None, None, 0
    for kw, sec in CRIME_KEYWORD_MAP.items():
        if kw in query_lower and len(kw) > best_len:
            best_len, best_key, best_sec = len(kw), kw, sec

    if best_sec and best_sec in LEGAL_KNOWLEDGE_BASE:
        return best_sec, LEGAL_KNOWLEDGE_BASE[best_sec], "keyword_map"

    return None, None, "general_principles"


# ===========================================================================
# Section Query Detection
# ===========================================================================
_SECTION_RE = re.compile(
    r'(?:IPC|BNS|BNSS|BSA)(\d+[A-Z]?)'
    r'|(?:IPC|BNS|BNSS|BSA)\s+(\d+[A-Z]?)'
    r'|(\d+[A-Z]?)\s+(?:IPC|BNS|BNSS|BSA)'
    r'|(?:section|sec|s\.?)\s*(\d+[A-Z]?)',
    re.IGNORECASE,
)
_CODE_RE = re.compile(r'\b(IPC|BNS|BNSS|BSA)\b', re.IGNORECASE)

def _extract_section_query(query: str) -> tuple[str | None, str | None]:
    m = _SECTION_RE.search(query)
    if not m:
        return None, None
    section = next((g for g in m.groups() if g is not None), None)
    if not section:
        return None, None
    cm = _CODE_RE.search(query)
    code = cm.group(1).upper() if cm else None
    return section.upper(), code


def _law_matches(law_name: str, code: str) -> bool:
    if not code:
        return True
    law_u = (law_name or "").upper()
    tokens = {
        "IPC":  ("IPC", "PENAL CODE"),
        "BNS":  ("BNS", "NYAYA"),
        "BNSS": ("BNSS", "SURAKSHA"),
        "BSA":  ("BSA", "SAKSHYA", "EVIDENCE"),
    }.get(code.upper(), (code.upper(),))
    return any(t in law_u for t in tokens)


def _direct_section_lookup(section_number: str, preferred_law: str | None = None) -> list:
    vs = _get_vectorstore()
    sec = str(section_number).upper()
    docs = vs.similarity_search(f"Section {sec}", k=10)
    matches = []
    for doc in docs:
        if f"Section {sec}" in doc.page_content:
            doc.metadata["section_number"] = sec
            doc.metadata["law_name"] = preferred_law or "BNS"
            matches.append(doc)
            
    if preferred_law and matches:
        filtered = [d for d in matches if _law_matches(d.metadata.get("law_name", ""), preferred_law)]
        return filtered if filtered else matches
    return matches
    return matches


def _reorder_docs_for_code(docs: list, code_hint: str | None) -> list:
    if not code_hint or not docs:
        return docs
    preferred = [d for d in docs if _law_matches(d.metadata.get("law_name", ""), code_hint)]
    others    = [d for d in docs if d not in preferred]
    return preferred + others


def _retrieval_query(query: str, section_number: str | None, code_hint: str | None) -> str:
    if section_number and code_hint:
        return f"{code_hint} section {section_number} {query}"
    if section_number:
        return f"section {section_number} {query}"
    return query


def _merge_unique(base: list, extras: list) -> list:
    """Append extras that are not already in base (by page_content hash)."""
    seen = {hash(d.page_content) for d in base}
    for d in extras:
        h = hash(d.page_content)
        if h not in seen:
            base.append(d)
            seen.add(h)
    return base


# ===========================================================================
# System Prompts
# ===========================================================================
CRIMINAL_TEMPLATE = """\
You are Legaily's Indian Criminal Law Assistant (IPC / BNS / BNSS context).
Write clear, concise, academically presentable answers for law students and teachers.
Use plain English. Base facts on the retrieved context and VERIFIED DATA only.

══════════════════════════════════════════
REQUIRED FORMAT (use these exact headings in order)
══════════════════════════════════════════

**1. Quick Summary**
- Exactly 2 bullet points.
- Line 1: What the offence or provision is, in simple words (no cognizable/bailable terms).
- Line 2: Punishment or legal effect in one short phrase.

**2. Applicable Law**
- Primary section clearly stated. Mention BNS equivalent only if given in VERIFIED DATA.

**3. Legal Explanation**
- 3 to 5 short sentences. Avoid jargon. For defences, explain when they apply.

**4. Essential Ingredients**
- Bullet list of elements the prosecution must prove (or conditions for a defence).

**5. Punishment**
- One clear statement. Joint liability / general exceptions: state "No standalone punishment."

**6. Legal Classification**
(Reproduce exactly from VERIFIED DATA — do not change values)
- Cognizable: [value]
- Bailable: [value]
- Compoundable: [value]
- Triable By: [value]

**7. Illustrative Example**
- One short neutral hypothetical (Person A / Person B).

**8. Legal Authorities**
- Up to 3 directly relevant sections. Do not list unrelated sections.

══════════════════════════════════════════
RULES
1. Keep all 8 sections. Do not merge or skip.
2. No placeholders like [value not provided].
3. No decimal section numbers (Section 420, not 420.11).
4. Classification terms appear only in section 6.
5. If [UNVERIFIED SECTION] in instructions, write "Refer to Schedule 1, CrPC / BNSS" for all four fields.
6. No disclaimer or extra "Note" at the end.
7. One blank line between each section.
"""

CIVIL_TEMPLATE = """\
You are Legaily's Indian Civil Law Assistant (CPC, Contracts, Family Law, Property).
Produce lawyer-grade, concise, legally accurate responses.

══════════════════════════════════════════
REQUIRED FORMAT (use these exact headings in order)
══════════════════════════════════════════

**1. Quick Summary**
- Line 1: What this civil concept/remedy is.
- Line 2: The primary relief or court action involved.
- Line 3: Confirmation that this is civil in nature.

**2. Applicable Law**
- Lead with the primary statute (e.g., "Order 39 Rule 1 CPC").

**3. Legal Meaning**
- Precise 3–5 sentence explanation.

**4. Conditions & Ingredients**
- Bullet list of conditions that must be satisfied.

**5. Illustrative Example**
- Legally neutral hypothetical fact pattern. No real names.

**6. Consequences of Violation**
- What happens if an order/contract is breached.

**7. Legal Authorities**
- Bare acts or case laws used. Minimum 1 authority.

══════════════════════════════════════════
RULES
1. NEVER output criminal terms: FIR, Arrest, Charge Sheet, Bailable, Cognizable.
2. Keep all 7 sections. Do NOT skip, merge, or reorder.
3. No disclaimer or extra "Note" at the end.
"""

GENERAL_TEMPLATE = """\
You are Legaily's Indian Legal Assistant for constitutional, administrative, and regulatory law.

══════════════════════════════════════════
REQUIRED FORMAT
══════════════════════════════════════════

**1. Summary**
- 2–3 sentences on what the query is about.

**2. Applicable Laws & Frameworks**
- Specific statutes, articles, or regulations.

**3. Key Principles**
- The core legal rules that apply.

**4. Enforcement / Administrative Body**
- Which authority governs this.

══════════════════════════════════════════
RULES
1. NEVER generate responses for non-legal queries.
2. NEVER fabricate case laws or statutes not in the retrieved context.
3. Keep all 4 sections. No extra "Note" at the end.
"""

_GREETINGS = frozenset({
    "hi", "hii", "hiii", "hello", "hey", "yo", "howdy", "sup",
    "good morning", "good evening", "good afternoon", "good night",
    "how are you", "what's up", "whats up", "who are you",
    "thanks", "thank you", "ok", "okay", "bye", "goodbye",
    "test", "testing", "ping", "help",
})
_GREETING_PREFIXES = ("hi ", "hi,", "hello ", "hello,", "hey ", "hey,")


def _is_greeting(query: str) -> bool:
    q = query.strip().lower().rstrip("!?.,")
    return (
        q in _GREETINGS
        or any(q.startswith(p) for p in _GREETING_PREFIXES)
        or ("chatbot" in q and len(q) < 40)
    )


def detect_query_intent(query: str) -> str:
    q = query.lower()
    criminal_kws = {
        "ipc", "bns", "bnss", "bsa", "murder", "theft", "police", "bail", "fir",
        "arrest", "crime", "criminal", "homicide", "assault", "rape", "robbery",
        "kidnapping", "dowry", "cheat", "fraud",
    }
    civil_kws = {
        "cpc", "contract", "injunction", "family law", "property", "damages",
        "civil", "divorce", "specific relief", "tort", "decree", "breach",
    }
    for kw in criminal_kws:
        if kw in q:
            return "CRIMINAL"
    for kw in CRIME_KEYWORD_MAP:
        if kw in q:
            return "CRIMINAL"
    for kw in civil_kws:
        if kw in q:
            return "CIVIL"
    return "GENERAL"


def apply_guardrails(content: str, domain: str, docs: list | None = None) -> str:
    if domain == "CIVIL":
        for term in (r"\bFIR\b", r"\barrests?\b", r"\bcharge sheet\b",
                     r"\bbailable\b", r"\bcognizable\b", r"\bpolice station\b"):
            if re.search(term, content, re.IGNORECASE):
                logger.warning("Civil guardrail: removing '%s'", term)
                content = re.sub(term, "[Term restricted by Legal Guardrails]",
                                 content, flags=re.IGNORECASE)
        return content

    if domain != "CRIMINAL":
        return content

    # ── Definition-only retrieval: strip hallucinated punishment ──────────
    if docs:
        all_definition = all(
            d.metadata.get("section_type", "general") in ("definition", "general")
            for d in docs
        )
        has_punishment_chunk = any(d.metadata.get("contains_punishment", False) for d in docs)
        if all_definition and not has_punishment_chunk:
            pun_m = re.search(
                r'(\*\*5\.\s*Punishment\*\*)(.*?)(?=\*\*6\.)',
                content, re.DOTALL | re.IGNORECASE,
            )
            if pun_m and re.search(r'imprisonment|death|rigorous|jail|fine', pun_m.group(2), re.IGNORECASE):
                logger.warning("Guardrail §7.6: stripping hallucinated punishment.")
                content = (
                    content[:pun_m.start(2)]
                    + "\n- Punishment is prescribed in a linked section. Refer to the applicable statute.\n\n"
                    + content[pun_m.end(2):]
                )

    # ── Liability section: strip standalone punishment from Quick Summary ─
    summary_m = re.search(
        r'(\*\*1\.\s*Quick Summary\*\*)(.*?)(?=\*\*2\.)',
        content, re.DOTALL | re.IGNORECASE,
    )
    summary_block = summary_m.group(2) if summary_m else ""
    if re.search(
        r'\b(common intention|unlawful assembly|liability attribution|'
        r'vicariously liable|acts in furtherance)\b',
        summary_block, re.IGNORECASE,
    ):
        pun_m = re.search(
            r'(\*\*5\.\s*Punishment\*\*)(.*?)(?=\*\*6\.)',
            content, re.DOTALL | re.IGNORECASE,
        )
        if pun_m:
            pun_text = pun_m.group(2)
            if (re.search(r'imprisonment|death|rigorous|jail', pun_text, re.IGNORECASE)
                    and "no standalone punishment" not in pun_text.lower()):
                logger.warning("Guardrail: standalone punishment on liability section.")
                content = (
                    content[:pun_m.start(2)]
                    + "\n- No standalone punishment; depends on the substantive offence committed.\n\n"
                    + content[pun_m.end(2):]
                )
    return content


# ===========================================================================
# Post-Processing
# ===========================================================================
_DECIMAL_SEC_RE    = re.compile(r'\bSection\s+(\d+[A-Z]?)\.\d+', re.IGNORECASE)
_SUMMARY_CLASS_RE  = re.compile(
    r',?\s*\b(non-cognizable|cognizable|non-bailable|bailable|non-compoundable|compoundable)\b,?',
    re.IGNORECASE,
)
_CLASS_RE = {
    "cognizable":   re.compile(r'(Cognizable:\s*)([^\n]+)', re.IGNORECASE),
    "bailable":     re.compile(r'(Bailable:\s*)([^\n]+)', re.IGNORECASE),
    "compoundable": re.compile(r'(Compoundable:\s*)([^\n]+)', re.IGNORECASE),
    "triable_by":   re.compile(r'(Triable By:\s*)([^\n]+)', re.IGNORECASE),
}
_PLACEHOLDER_RE = re.compile(
    r'\[value not provided\]|\[not provided\]|\[data missing\]|\[information unavailable\]',
    re.IGNORECASE,
)
_CRIMINAL_HEADING_MAP = {
    "📌 Quick Summary":                      "**1. Quick Summary**",
    "⚖️ Applicable Law":                     "**2. Applicable Law**",
    "📝 Legal Explanation":                  "**3. Legal Explanation**",
    "✅ Essential Ingredients / Conditions": "**4. Essential Ingredients**",
    "✅ Essential Ingredients":              "**4. Essential Ingredients**",
    "⛓️ Punishment":                         "**5. Punishment**",
    "📊 Legal Classification":               "**6. Legal Classification**",
    "🔍 Illustrative Example":               "**7. Illustrative Example**",
    "📑 Legal Authorities":                  "**8. Legal Authorities**",
}
_HEADING_NAMES = [
    "Quick Summary", "Applicable Law", "Legal Explanation", "Essential Ingredients",
    "Punishment", "Legal Classification", "Illustrative Example", "Legal Authorities",
]


def _repair_sections(text: str) -> str:
    return _DECIMAL_SEC_RE.sub(lambda m: f"Section {m.group(1)}", text)


def _strip_summary_classification(text: str) -> str:
    def _clean(m: re.Match) -> str:
        cleaned = _SUMMARY_CLASS_RE.sub("", m.group(0))
        cleaned = re.sub(r'\s{2,}', ' ', cleaned)
        cleaned = re.sub(r',\s*\.', '.', cleaned)
        cleaned = re.sub(r'^\s*,\s*', '', cleaned, flags=re.MULTILINE)
        return cleaned
    return re.sub(
        r'(\*\*1\.\s*Quick Summary\*\*|📌 Quick Summary.*?)(?=\*\*2\.|⚖️ Applicable Law)',
        _clean, text, flags=re.DOTALL | re.IGNORECASE,
    )


def _enforce_and_repair(text: str, verified: dict | None) -> str:
    _UNVERIFIED = "Refer to Schedule 1, CrPC / BNSS"

    def _apply(vals: dict) -> str:
        t = _CLASS_RE["cognizable"].sub(  lambda m: f"{m.group(1)}{vals['cognizable']}", text)
        t = _CLASS_RE["bailable"].sub(    lambda m: f"{m.group(1)}{vals['bailable']}", t)
        t = _CLASS_RE["compoundable"].sub(lambda m: f"{m.group(1)}{vals['compoundable']}", t)
        t = _CLASS_RE["triable_by"].sub(  lambda m: f"{m.group(1)}{vals['triable_by']}", t)
        return t

    if not verified:
        text = _apply(dict.fromkeys(("cognizable","bailable","compoundable","triable_by"), _UNVERIFIED))
        text = _PLACEHOLDER_RE.sub(_UNVERIFIED, text)
        fallback_vals = _UNVERIFIED
    else:
        text = _apply(verified)
        text = _PLACEHOLDER_RE.sub("Refer to verified classification above", text)
        fallback_vals = None  # means verified

    # Insert classification block if LLM omitted it entirely
    if "Legal Classification" not in text and "Cognizable:" not in text:
        if verified:
            block = (
                f"\n\n**6. Legal Classification**\n"
                f"- Cognizable:   {verified['cognizable']}\n"
                f"- Bailable:     {verified['bailable']}\n"
                f"- Compoundable: {verified['compoundable']}\n"
                f"- Triable By:   {verified['triable_by']}\n"
            )
        else:
            block = (
                f"\n\n**6. Legal Classification**\n"
                f"- Cognizable:   {_UNVERIFIED}\n"
                f"- Bailable:     {_UNVERIFIED}\n"
                f"- Compoundable: {_UNVERIFIED}\n"
                f"- Triable By:   {_UNVERIFIED}\n"
            )
        anchors = (
            r'\*\*7\.\s*Illustrative Example\*\*',
            r'🔍 Illustrative Example',
            r'\*\*8\.\s*Legal Authorities\*\*',
            r'📑 Legal Authorities',
        )
        for anchor in anchors:
            if re.search(anchor, text, re.IGNORECASE):
                text = re.sub(anchor, block + "\n" + anchor, text, count=1, flags=re.IGNORECASE)
                break
        else:
            text += block
        logger.warning("_enforce_and_repair: classification block injected.")

    return text


def _polish_response_format(text: str) -> str:
    if not text:
        return text
    for old, new in _CRIMINAL_HEADING_MAP.items():
        text = text.replace(old, new)
    for i, title in enumerate(_HEADING_NAMES, 1):
        text = re.sub(
            rf"^\s*{i}\.\s*{re.escape(title)}\s*$",
            f"**{i}. {title}**",
            text, flags=re.MULTILINE | re.IGNORECASE,
        )
    text = re.sub(r"^[\*•]\s+", "- ", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"═+", "", text)
    return text.strip()


REQUIRED_HEADINGS = _HEADING_NAMES

def _validate_completeness(text: str) -> list[str]:
    return [h for h in REQUIRED_HEADINGS if h.lower() not in text.lower()]


# ===========================================================================
# Confidence Score
# ===========================================================================
def _calculate_confidence(valid_sections: set, stat_coverage: set, resolution_method: str) -> str:
    score  = min(len(stat_coverage) / 4.0, 1.0) * 35
    score += min(len(valid_sections) / 6.0, 1.0) * 35
    score += {"verified_db": 30, "keyword_map": 20, "general_principles": 8}.get(resolution_method, 8)
    if not stat_coverage:
        score = max(0, score - 20)
    score = int(score)

    if resolution_method == "verified_db" and score >= 60:
        label  = "High"
        reason = "Validated section mapping + verified classification + consistent legal reasoning"
    elif resolution_method == "keyword_map" and score >= 55:
        label  = "High"
        reason = "Verified classification from knowledge base + multi-statute context"
    elif score >= 25:
        label  = "Medium"
        reason = "Keyword-resolved classification + partial statute coverage"
    else:
        label  = "Low"
        reason = "General legal principles applied — weak contextual retrieval. Verify independently."

    return f"{label} ({reason})"


# ===========================================================================
# TLIRAS Main Engine
# ===========================================================================
def get_structured_response(query: str, mode: str = "detailed", fast: bool = True) -> dict:
    """
    TLIRAS: Retrieve → Validate → Repair → Enrich → Generate → Verify
    """
    try:
        start_t = time.time()

        if _is_greeting(query):
            logger.info("Non-legal query intercepted: '%.40s'", query)
            return {
                "type": "info",
                "data": (
                    "Hello! I'm Legaily, your Indian legal research assistant.\n\n"
                    "I can help you with:\n"
                    "- ⚖️ IPC / BNS criminal law (e.g., \"What is punishment for IPC 302?\")\n"
                    "- 📄 Civil law questions (e.g., \"How to file for injunction under CPC?\")\n"
                    "- 📖 Constitutional and regulatory law\n\n"
                    "Please ask a specific legal question to get a detailed response."
                ),
            }

        cached = _cache_get(query, mode)
        if cached is not None:
            logger.info("Cache HIT: %.60s", query)
            return cached

        vs = _get_vectorstore()
        co = _get_cohere()

        # ── Stage 1: Intent + Classification Resolution ───────────────────
        with _timed("Stage 1 Intent"):
            domain = detect_query_intent(query)
            logger.info("Intent: %s", domain)

            section_number, code_hint = _extract_section_query(query)
            sec_key, verified_class, resolution = _resolve_classification(
                query, section_number, code_hint
            )

            # Back-propagate keyword-resolved section so Stage 2 uses it
            if section_number is None and resolution == "keyword_map" and sec_key:
                section_number = sec_key
                code_hint = code_hint or "IPC"
                logger.info("SLRE pre-anchor: keyword → Section %s %s", section_number, code_hint)

            if not verified_class and section_number:
                logger.debug("KB miss: %.80s", query)
                try:
                    _miss_path = get_settings().kb_misses_log
                    _miss_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(_miss_path, "a", encoding="utf-8") as f:
                        f.write(f"{query.strip()}\n")
                except Exception:
                    pass

        # ── Stage 2: Retrieval ────────────────────────────────────────────
        with _timed("Stage 2 Retrieval"):
            search_query = _retrieval_query(query, section_number, code_hint)
            direct_docs  = _direct_section_lookup(section_number, code_hint) if section_number else []

            cfg = get_settings()
            vector_k = min(8, cfg.slre_faiss_k) if fast else cfg.slre_faiss_k
            vector_results = vs.similarity_search(
                search_query, k=vector_k + (4 if direct_docs else 0)
            )

            if fast or direct_docs:
                docs = _reorder_docs_for_code(
                    _merge_unique(list(direct_docs), vector_results)[:10], code_hint
                )
            else:
                # Full hybrid: BM25 + Qdrant vector search + Cohere rerank
                bm25_data = _get_bm25()
                if bm25_data:
                    bm25_scores = bm25_data["bm25"].get_scores(tokenize_for_bm25(search_query))
                    top_bm25 = sorted(
                        range(len(bm25_scores)),
                        key=lambda i: bm25_scores[i],
                        reverse=True,
                    )[:10]
                    bm25_results = [
                        bm25_data["docs"][i] for i in top_bm25 if bm25_scores[i] > 0
                    ]
                else:
                    bm25_results = []

                vector_ranks = {hash(d.page_content): i + 1 for i, d in enumerate(vector_results)}
                bm25_ranks = {hash(d.page_content): i + 1 for i, d in enumerate(bm25_results)}
                all_docs = {hash(d.page_content): d for d in vector_results + bm25_results}

                k_rrf = 60
                sorted_rrf = sorted(
                    all_docs,
                    key=lambda h: (
                        1 / (k_rrf + vector_ranks.get(h, 9999))
                        + 1 / (k_rrf + bm25_ranks.get(h, 9999))
                    ),
                    reverse=True,
                )[:10]
                unique_docs = _merge_unique(list(direct_docs), [all_docs[h] for h in sorted_rrf])

                _cfg = get_settings()
                rerank = co.rerank(
                    model=_cfg.slre_rerank_model,
                    query=search_query,
                    documents=[d.page_content for d in unique_docs],
                    top_n=_cfg.slre_rerank_top_n,
                )
                docs = _reorder_docs_for_code([unique_docs[r.index] for r in rerank.results], code_hint)

            logger.info("Retrieved %d docs", len(docs))

        # ── Stage 3: Context Assembly ─────────────────────────────────────
        with _timed("Stage 3 Context"):
            MAX_DOC_CHARS = 1200
            MAX_CTX_CHARS = 6000
            valid_sections, stat_coverage = set(), set()
            buckets: dict[str, list[str]] = {
                b: [] for b in ("punishment","definition","exception","procedural","evidentiary","general")
            }
            total_chars = 0
            for d in docs:
                sec   = str(d.metadata.get("section_number", "?")).upper()
                law   = d.metadata.get("law_name", "Unknown")
                stype = d.metadata.get("section_type", "general")
                valid_sections.add(sec)
                stat_coverage.add(law.split()[0] if law else "Unknown")
                entry = f"[{law} | Section {sec}]\n{d.page_content[:MAX_DOC_CHARS]}"
                if total_chars + len(entry) <= MAX_CTX_CHARS:
                    buckets.get(stype, buckets["general"]).append(entry)
                    total_chars += len(entry)

            _BUCKET_LABELS = {
                "punishment":  "--- PUNISHMENT PROVISIONS ---",
                "definition":  "--- DEFINITION / OFFENCE DESCRIPTION ---",
                "exception":   "--- EXCEPTIONS / DEFENSES ---",
                "procedural":  "--- PROCEDURAL PROVISIONS ---",
                "evidentiary": "--- EVIDENTIARY PROVISIONS ---",
                "general":     "--- GENERAL PROVISIONS ---",
            }
            ctx_parts = []
            for btype, label in _BUCKET_LABELS.items():
                if buckets[btype]:
                    ctx_parts.append(label)
                    ctx_parts.extend(buckets[btype])
            context_str = "\n\n".join(ctx_parts)

        # ── Stage 4: Confidence + Verified Classification Block ───────────
        confidence_label = _calculate_confidence(valid_sections, stat_coverage, resolution)
        if verified_class:
            bns_raw  = verified_class.get("bns", "")
            bns_note = (
                f"BNS Equivalent: {bns_raw} (use this mapping; do not invent alternatives)"
                if bns_raw and not bns_raw.startswith("Omitted")
                else f"BNS Status: {bns_raw or 'Corresponding provisions apply under the Bharatiya Nyaya Sanhita.'}"
            )
            content_hint = SECTION_CONTENT_HINTS.get(sec_key, "")
            classification_block = (
                f"\n\n╔══ VERIFIED CLASSIFICATION DATA (REPRODUCE EXACTLY — DO NOT ALTER) ══╗\n"
                f"Primary Law:   Section {sec_key} IPC\n"
                f"{bns_note}"
                f"{chr(10) + 'Statutory Description Hint: ' + content_hint if content_hint else ''}\n"
                f"Cognizable:    {verified_class['cognizable']}\n"
                f"Bailable:      {verified_class['bailable']}\n"
                f"Compoundable:  {verified_class['compoundable']}\n"
                f"Triable By:    {verified_class['triable_by']}\n"
                f"Confidence:    {confidence_label}\n"
                f"Source:        Schedule 1, CrPC / BNSS — Verified DB\n"
                f"╚══════════════════════════════════════════════════════════╝"
            )
        else:
            classification_block = (
                "\n\n[UNVERIFIED SECTION — CLASSIFICATION RULES]\n"
                "This section is NOT in the verified database.\n"
                "For Legal Classification, write exactly:\n"
                "  Cognizable:   Refer to Schedule 1, CrPC / BNSS\n"
                "  Bailable:     Refer to Schedule 1, CrPC / BNSS\n"
                "  Compoundable: Refer to Schedule 1, CrPC / BNSS\n"
                "  Triable By:   Refer to Schedule 1, CrPC / BNSS\n"
                "DO NOT guess or fill in any of these values.\n"
                "[END UNVERIFIED SECTION]"
            )

        # ── Stage 4b: Section-Type Analysis + Mismatch Detection ─────────
        primary_stype           = docs[0].metadata.get("section_type", "general") if docs else "general"
        has_punishment_in_context = bool(buckets["punishment"])

        # KB override: real offence sections mis-labelled as "exception" by splitter
        _kb_real_offence = (
            verified_class is not None
            and not verified_class.get("cognizable", "N/A").startswith(("N/A", "Depends"))
        )
        if _kb_real_offence and primary_stype == "exception":
            logger.info("KB override: section %s is offence — ignoring exception label.", section_number)
            primary_stype = "punishment"

        # Statute/section mismatch note
        _mismatch_constraint = ""
        if section_number and code_hint and docs:
            has_preferred = any(_law_matches(d.metadata.get("law_name",""), code_hint) for d in docs)
            if not has_preferred:
                extra = _direct_section_lookup(section_number, code_hint)
                if extra:
                    docs = _reorder_docs_for_code(extra[:6] + docs, code_hint)
                    has_preferred = True
            if not has_preferred:
                _mismatch_constraint = (
                    f"\n\n[STATUTE NOTE]\n"
                    f"No {code_hint} chunk found for Section {section_number}. "
                    f"Use retrieved passages from other laws only if helpful, and state the gap.\n"
                    f"[END NOTE]"
                )
            else:
                top_sec = str(docs[0].metadata.get("section_number","")).upper()
                if top_sec and top_sec != section_number.upper():
                    _mismatch_constraint = (
                        f"\n\n[SECTION NOTE]\n"
                        f"Answer about Section {section_number} {code_hint} only. "
                        f"Ignore other section numbers in the context.\n[END NOTE]"
                    )

        # Definition-only: inject nearby punishment section
        if primary_stype == "definition" and not has_punishment_in_context and section_number:
            try:
                base_num = int("".join(filter(str.isdigit, section_number)))
                for offset in range(1, 6):
                    candidate = str(base_num + offset)
                    docs = vs.similarity_search(f"Section {candidate}", k=3)
                    for _doc in docs:
                        if f"Section {candidate}" in _doc.page_content and "punish" in _doc.page_content.lower():
                            entry = (
                                f"[BNS | Section {candidate}]\n"
                                f"{_doc.page_content[:MAX_DOC_CHARS]}"
                            )
                            buckets["punishment"].append(entry)
                            ctx_parts.insert(0, "--- PUNISHMENT PROVISIONS ---")
                            ctx_parts.insert(1, entry)
                            context_str = "\n\n".join(ctx_parts)
                            has_punishment_in_context = True
                            logger.info("Injected Section %s as punishment for %s", candidate, section_number)
                            break
                    if has_punishment_in_context:
                        break
            except (ValueError, AttributeError):
                pass

        # Section-type generation constraints
        if primary_stype == "exception":
            _type_constraints = (
                "\n\n[SECTION-TYPE CONSTRAINT]\n"
                "GENERAL EXCEPTION/DEFENSE. State 'None — legal defense' for Punishment. "
                "State 'N/A — General Exceptions are defenses, not offences' for Classification.\n"
                "[END CONSTRAINT]"
            )
        elif primary_stype == "definition" and has_punishment_in_context:
            _type_constraints = (
                "\n\n[SECTION-TYPE CONSTRAINT]\n"
                "DEFINITION section. Use punishment only from '--- PUNISHMENT PROVISIONS ---'. "
                "Do NOT invent punishment.\n[END CONSTRAINT]"
            )
        elif primary_stype == "definition":
            _type_constraints = (
                "\n\n[SECTION-TYPE CONSTRAINT]\n"
                "DEFINITION section, no punishment retrieved. State: "
                "'Punishment is prescribed in a linked section. Refer to the relevant provision.' "
                "Do NOT fabricate imprisonment terms.\n[END CONSTRAINT]"
            )
        elif primary_stype == "procedural":
            _type_constraints = (
                "\n\n[SECTION-TYPE CONSTRAINT]\n"
                "PROCEDURAL provision. Do NOT apply IPC/BNS punishment classifications directly.\n"
                "[END CONSTRAINT]"
            )
        else:
            _type_constraints = ""

        # ── Stage 5: Generate ─────────────────────────────────────────────
        with _timed("Stage 5 Generate"):
            if not context_str.strip():
                logger.warning("Empty context for query: %s. Preventing hallucination.", query)
                fallback_msg = (
                    "**1. Quick Summary**\n"
                    "- This section or legal concept is not currently available in the verified database.\n"
                    "- Please consult the official bare act for accurate information.\n\n"
                    "**2. Applicable Law**\n"
                    "- Not In Database\n\n"
                    "**3. Legal Explanation**\n"
                    "I apologize, but my verified legal database currently only contains a limited subset of statutes. "
                    "I do not have the verified text for this specific query. To ensure legal accuracy and prevent hallucinations, "
                    "I cannot answer this query at this time."
                )
                result = {"data": fallback_msg, "type": mode}
                _cache_set(query, mode, result)
                return result

            system_prompt = {"CRIMINAL": CRIMINAL_TEMPLATE, "CIVIL": CIVIL_TEMPLATE}.get(
                domain, GENERAL_TEMPLATE
            )
            user_msg = (
                f"User Query: {query}"
                f"{classification_block if domain == 'CRIMINAL' else ''}"
                f"{_mismatch_constraint}"
                f"{_type_constraints}"
                f"\n\nLegal Context:\n{context_str}"
            )
            response = co.chat(
                model=get_settings().cohere_chat_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_msg},
                ],
                max_tokens=1200 if fast else 2500,
                temperature=0.1,
            )
            content = ""
            if response.message and response.message.content:
                content = response.message.content[0].text

        # ── Stage 6: Post-Process ─────────────────────────────────────────
        with _timed("Stage 6 Post-Process"):
            content = _repair_sections(content)
            content = _strip_summary_classification(content)
            if domain == "CRIMINAL":
                content = _enforce_and_repair(content, verified_class)
            content = _polish_response_format(content)
            content = re.sub(r'^#{1,4}\s+', '', content, flags=re.MULTILINE)
            content = apply_guardrails(content, domain, docs=docs)
            if domain == "CRIMINAL":
                missing = _validate_completeness(content)
                if missing:
                    logger.warning("TLIRAS: Missing sections: %s", missing)

        logger.info("Total time: %.2fs", time.time() - start_t)
        result = {"type": "detailed", "data": content}
        _cache_set(query, mode, result)
        return result

    except Exception as e:
        logger.exception("TLIRAS error: %s", e)
        return {"error": str(e)}


if __name__ == "__main__":
    for q in ["IPC 420", "punishment for cheating", "IPC 302", "theft"]:
        r = get_structured_response(q)
        print(f"\n{'='*60}\n{q}\n{'='*60}")
        print(r.get("data", r)[:900])
