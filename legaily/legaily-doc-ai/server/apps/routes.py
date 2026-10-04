from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile, Form
from fastapi.responses import JSONResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
import os
from apps.config.settings import get_settings


from fastapi import Request
import jwt
from jwt import PyJWTError

def verify_token(
    request: Request,
    authorization: str = Header(default=""),
) -> dict:
    """
    Validates user JWT token (via 'Authorization: Bearer <token>' header or 'token' cookie).
    If REQUIRE_AUTH is false or in dev mode without token, permits dev testing.
    """
    settings = get_settings()

    # Extract JWT from Authorization header or httpOnly cookie
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif "token" in request.cookies:
        token = request.cookies.get("token")

    # If no token provided: check if enforcement is active
    if not token:
        if os.getenv("REQUIRE_AUTH", "false").lower() != "true":
            # Dev / local mode
            return {"role": "anonymous_dev"}
        raise HTTPException(status_code=401, detail="Authentication required: No token provided.")

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired.")
    except PyJWTError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")


# Shorthand dependency alias used in every protected route
_auth = Depends(verify_token)
from apps.services.ocr import extract_text
from apps.services.summarizer import summarize_text
from apps.services.chat import chat as legal_chat
from apps.services.qa_summary import qa_over_summary
from apps.services.drafter import generate_draft
from apps.services.slre import get_structured_response

router = APIRouter()


@router.get("/health/", dependencies=[Depends(verify_token)])
async def health_check():
    """Check connectivity to Redis, Qdrant, TEI, and Celery broker."""
    import httpx
    import redis as redis_lib
    from apps.config.settings import get_settings
    from apps.services.rag_engine import get_collection_point_count

    settings = get_settings()
    status = {"status": "ok", "services": {}}

    try:
        r = redis_lib.from_url(settings.redis_url, socket_connect_timeout=2)
        r.ping()
        status["services"]["redis"] = "ok"
    except Exception as e:
        status["services"]["redis"] = f"error: {e}"
        status["status"] = "degraded"

    try:
        point_count = get_collection_point_count("statutes")
        status["services"]["qdrant"] = f"ok ({point_count} statute vectors)"
        if point_count == 0:
            status["status"] = "degraded"
    except Exception as e:
        status["services"]["qdrant"] = f"error: {e}"
        status["status"] = "degraded"

    if settings.tei_url:
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(f"{settings.tei_url.rstrip('/')}/health")
                status["services"]["embeddings"] = (
                    "ok" if resp.status_code == 200 else f"error: {resp.status_code}"
                )
                if resp.status_code != 200:
                    status["status"] = "degraded"
        except Exception as e:
            status["services"]["embeddings"] = f"error: {e}"
            status["status"] = "degraded"
    else:
        status["services"]["embeddings"] = "local (no TEI_URL set)"

    return status


class ChatRequest(BaseModel):
    message: str
    history: list[dict] | None = None
    mode: str = "detailed"

class QASummaryRequest(BaseModel):
    question: str
    summary_text: str = ""
    full_text: str = ""
    history: list[dict] | None = None

class DraftRequest(BaseModel):
    template_id: str
    data: dict
    refine_tone: bool = False


@router.post("/qa_summary/", dependencies=[Depends(verify_token)])
async def qa_summary_endpoint(body: QASummaryRequest):
    """Answers a question based on a provided summary using RAG."""
    try:
        reply = await run_in_threadpool(
            qa_over_summary,
            body.summary_text,
            body.question,
            body.history,
            full_text=body.full_text,
        )
        return {"reply": reply}
    except Exception as e:
        return JSONResponse(status_code=500, content={"message": str(e)})

def _safe_str(s) -> str:
    """Strip surrogate characters that cause UnicodeEncodeError in Starlette's
    UTF-8 encoder.
    Cohere emoji responses can contain surrogate pairs (\\uD800-\\uDFFF) that
    are invalid UTF-8."""
    return str(s).encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")


@router.post("/chat/", dependencies=[Depends(verify_token)])
async def chat_endpoint(body: ChatRequest):
    """Legal AI Assistant: fast SLRE for statute queries; simple chat otherwise."""
    import traceback as _tb
    import logging as _log
    import re as _re
    from apps.services.slre import _extract_section_query, CRIME_KEYWORD_MAP

    _logger = _log.getLogger(__name__)
    msg = (body.message or "").strip()
    section_number, code_hint = _extract_section_query(msg)
    msg_lower = msg.lower()
    use_slre = bool(
        section_number
        or _re.search(r"\b(ipc|bns|bnss|bsa|section|sec\.?)\b", msg, _re.I)
        or any(kw in msg_lower for kw in CRIME_KEYWORD_MAP)
    )

    if not use_slre:
        reply = await run_in_threadpool(legal_chat, msg, body.history)
        return JSONResponse(content={"reply": _safe_str(reply), "type": "raw"})

    try:
        result = await run_in_threadpool(get_structured_response, msg, body.mode, fast=True)

        if not isinstance(result, dict):
            raise ValueError(f"Unexpected SLRE result type: {type(result)}")

        if "error" in result:
            reply = await run_in_threadpool(legal_chat, body.message, body.history)
            return JSONResponse(content={"reply": _safe_str(reply), "type": "raw"})

        data = result.get("data")
        rtype = result.get("type", "detailed")

        if data is None:
            raise ValueError("SLRE returned None for 'data' field.")

        return JSONResponse(content={"reply": _safe_str(data), "type": _safe_str(rtype)})

    except Exception as e:
        _logger.error("chat_endpoint error: %s\n%s", e, _tb.format_exc())
        return JSONResponse(status_code=500, content={"message": _safe_str(e)})

# Summarization endpoint (unchanged)
@router.post("/process/", dependencies=[Depends(verify_token)])
async def process_file(file: UploadFile = File(...), action: str = Form("summarize")):
    try:
        text = await extract_text(file)

        if action == "summarize":
            result = await run_in_threadpool(summarize_text, text)
        else:
            return JSONResponse(status_code=400, content={"message": "Invalid action specified"})

        return {"result": result, "full_text": text}
    except Exception as e:
        return JSONResponse(status_code=500, content={"message": str(e)})

# Unified translation endpoint using async Celery Tasks
@router.post("/translate/", dependencies=[Depends(verify_token)])
async def google_translate_file(
    file: UploadFile = File(...), 
    target_language: str = Form(...)
):
    try:
        text = await extract_text(file)

        # Indian languages with reliable support (Google Translate API + gtx/LibreTranslate/MyMemory)
        google_languages = {
            "english": "en",
            "hindi": "hi",
            "kannada": "kn",
            "tamil": "ta",
            "telugu": "te",
            "marathi": "mr",
            "malayalam": "ml",
            "bengali": "bn",
            "gujarati": "gu",
            "punjabi": "pa",
            "assamese": "as",
            "urdu": "ur",
            "odia": "or",
        }

        target_language_lower = target_language.lower()

        if target_language_lower not in google_languages:
            return JSONResponse(status_code=400, content={"message": "Unsupported language"})

        language_code = google_languages[target_language_lower]
        
        # Dispatch the translation to Celery Worker
        from apps.worker import translate_text_task
        task = translate_text_task.delay(text, language_code)

        return {"task_id": task.id, "status": "processing"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"message": str(e)})

@router.get("/translate/status/{task_id}", dependencies=[Depends(verify_token)])
async def get_translation_status(task_id: str):
    from celery.result import AsyncResult
    from apps.worker import celery_app
    
    res = AsyncResult(task_id, app=celery_app)
    if res.state in ("PENDING", "STARTED", "RETRY"):
        return {"status": "processing", "state": res.state}
    if res.state == "SUCCESS":
        return {"status": "completed", "result": res.result}
    if res.state == "FAILURE":
        return {"status": "failed", "error": str(res.result)}
    return {"status": "failed", "state": res.state, "error": str(res.info)}


@router.post("/draft/", dependencies=[Depends(verify_token)])
async def draft_endpoint(body: DraftRequest):
    """Generates a court-ready legal draft."""
    try:
        result = await run_in_threadpool(generate_draft, body.template_id, body.data, body.refine_tone)
        return {"result": result}
    except Exception as e:
        return JSONResponse(status_code=500, content={"message": str(e)})
