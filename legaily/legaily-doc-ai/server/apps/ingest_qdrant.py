import os
import sys
from pathlib import Path
from dotenv import load_dotenv

_server_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_server_root))
load_dotenv(_server_root / ".env")

import logging
from apps.services.slre import SECTION_CONTENT_HINTS
from apps.services.rag_engine import build_qdrant_from_texts, get_qdrant_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_ingest():
    client = get_qdrant_client()
    collection_name = "statutes"

    try:
        if client.collection_exists(collection_name):
            logger.info("Recreating collection '%s'...", collection_name)
            client.delete_collection(collection_name)
    except Exception as e:
        logger.warning("Error checking collection: %s", e)

    logger.info("Building documents from slre.py hints...")
    texts = [f"Section {section}:\n{content}" for section, content in SECTION_CONTENT_HINTS.items()]

    if not texts:
        logger.error("No texts found to ingest.")
        return

    logger.info("Ingesting %d documents into Qdrant in a single batch...", len(texts))
    build_qdrant_from_texts(
        texts,
        collection_name=collection_name,
        chunk_size=1000,
        chunk_overlap=100,
    )
    logger.info("Ingestion complete.")


if __name__ == "__main__":
    run_ingest()
