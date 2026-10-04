import cohere
import os
import re

from apps.config.settings import get_settings

# Keywords that indicate a legal case/judgment document
_LEGAL_CASE_INDICATORS = [
    "petitioner", "respondent", "bench", "judgment", "supreme court",
    "high court", "vs", "v.", "citation", "headnote", "act", "article",
    "writ petition", "civil appeal", "criminal appeal", "date of judgment",
    "judges", "cj", "j.", "plaintiff", "defendant", "ratio decidendi",
    "obiter dicta", "order", "appeal", "court of",
]

# Keywords that indicate a legal contract/agreement (not a court judgment)
_LEGAL_CONTRACT_INDICATORS = [
    "agreement", "licensor", "licensee", "party", "parties", "clause",
    "warranty", "warranties", "termination", "liability", "intellectual property",
    "schedule", "execution", "hereby grants", "effective date", "charges",
    "invoice", "breach", "indemnity", "confidentiality", "term of",
    "governing law", "jurisdiction", "assignment", "force majeure",
]


def _looks_like_legal_contract(text: str) -> bool:
    """Heuristic: text likely represents a legal contract or agreement."""
    if not text or len(text) < 100:
        return False
    sample = text[:12000].lower()
    hits = sum(1 for k in _LEGAL_CONTRACT_INDICATORS if k in sample)
    return hits >= 3


def _looks_like_legal_case(text: str) -> bool:
    """Heuristic: text likely represents an Indian court judgment/case."""
    if not text or len(text) < 100:
        return False
    sample = text[:12000].lower()
    hits = sum(1 for k in _LEGAL_CASE_INDICATORS if k in sample)
    return hits >= 3


def _build_legal_contract_prompt(text: str) -> str:
    """Structured prompt for summarizing legal contracts/agreements for lawyers and judges."""
    max_chars = get_settings().summary_max_chars
    if len(text) > max_chars:
        text = text[:max_chars] + "\n\n[... text truncated ...]"

    return """You are summarizing a legal contract or agreement for lawyers and judges. Extract and present the following so a reader instantly understands the document. Use bullet points or short sections. If a field is not found, write "Not specified."

1. **Document Type**: e.g., Software Licence Agreement, NDA, Service Agreement
2. **Parties**: Who are the contracting parties (e.g., Licensor, Licensee; Buyer, Seller)
3. **Subject Matter**: What is being contracted (software, services, IP, etc.)
4. **Key Definitions**: Important defined terms (e.g., Software, Effective Date, Charges, Term)
5. **Main Obligations**: Core duties of each party
6. **Payment / Charges**: How much, when, payment terms
7. **Term & Termination**: Duration, notice period, termination for cause/convenience
8. **Warranties & Limitations**: Key warranties; exclusion of implied warranties
9. **Liability**: Caps, exclusions (death/personal injury, fraud often non-excludable)
10. **Governing Law & Jurisdiction**: Which law and courts apply
11. **Important Clauses**: Any critical provisions (IP assignment, confidentiality, indemnity, etc.)

End with **Key Terms at a Glance**: A short bullet list of the most important legal terms and their effect.

Write only the structured summary. No preamble. Use plain English. Be concise but complete enough for quick review.

---
Document:
""" + text


def _build_legal_case_prompt(text: str) -> str:
    """Structured prompt for summarizing legal cases with key case elements."""
    # Truncate very long inputs but keep key metadata at the start
    max_chars = get_settings().summary_max_chars
    if len(text) > max_chars:
        text = text[:max_chars] + "\n\n[... text truncated ...]"

    return """You are summarizing an Indian legal case/judgment. Extract and present the following in a clear, structured format. Use bullet points or short sections. If a field is not found, write "Not specified."

1. **Case Name**: Petitioner vs Respondent (from the heading)
2. **Date of Judgment**: 
3. **Court & Bench**: Names of judges
4. **Citation**: e.g., AIR, SCR, SCC citations
5. **Acts/Articles Involved**: Key statutes and constitutional articles
6. **Facts (Brief)**: Core facts leading to the dispute (2–4 sentences)
7. **Issues**: Main legal questions the court decided
8. **Judgment/Outcome**: Who won; relief granted; orders passed
9. **Key Legal Principles**: Important ratio/legal holdings (bullet points)

Write only the structured summary. No preamble. Use plain English.

---
Document:
""" + text


def _build_generic_prompt(text: str, length_instruction: str) -> str:
    return f"Summarize the following text {length_instruction}. Do not add any introduction or meta-comment, only the summary.\n\n{text}"


def summarize_text(text):
    """
    Summarize text using Cohere API. For legal cases, produces a structured
    case summary (parties, bench, issues, judgment, etc.). Otherwise, produces
    a concise summary.
    """
    if not text or not text.strip():
        return "No text content to summarize."

    try:
        cohere_api_key = get_settings().cohere_api_key
        if not cohere_api_key:
            return "Summarization unavailable: COHERE_API_KEY is not configured."

        co = cohere.ClientV2(api_key=cohere_api_key)
        is_contract = _looks_like_legal_contract(text)
        is_case = _looks_like_legal_case(text)

        if is_contract:
            message = _build_legal_contract_prompt(text)
        elif is_case:
            message = _build_legal_case_prompt(text)
        else:
            word_count = len(text.split())
            if word_count < 30:
                length_instruction = "in 1–2 sentences"
            elif word_count < 100:
                length_instruction = "in a short paragraph"
            else:
                length_instruction = "in a concise paragraph (key points only)"
            message = _build_generic_prompt(text, length_instruction)

        model = get_settings().cohere_chat_model
        response = co.chat(
            model=model,
            messages=[{"role": "user", "content": message}],
        )

        if response.message and getattr(response.message, "content", None) and len(response.message.content) > 0:
            first = response.message.content[0]
            return getattr(first, "text", str(first)) or "No summary returned."
        return "No summary returned."

    except Exception as e:
        return f"Error during summarization: {str(e)}"
