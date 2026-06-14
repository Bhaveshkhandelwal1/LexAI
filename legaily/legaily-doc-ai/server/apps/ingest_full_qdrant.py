import os
import sys
import re
from pathlib import Path
from dotenv import load_dotenv

_server_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_server_root))
load_dotenv(_server_root / ".env")

import logging
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_qdrant import QdrantVectorStore
from apps.services.rag_engine import get_qdrant_client, get_embeddings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATA_DIR = Path("/app/data")

def parse_statute_file(file_path: Path, law_name: str) -> list[dict]:
    if not file_path.exists():
        logger.warning(f"File not found: {file_path}")
        return []
        
    text = file_path.read_text(encoding="utf-8")
    sections = []
    
    # Heuristics for finding sections based on the law
    if law_name == "IPC":
        # Format: [s 1] Title...
        pattern = r"\[s\s+(\d+[A-Z]?)\]"
    else:
        # Format: 1. (1) Title... or 15. Title...
        pattern = r"(?m)^(\d+[A-Z]?)\.\s*"
        
    parts = re.split(pattern, text)
    
    # parts[0] is preamble/intro
    # parts[1] is section number, parts[2] is text, etc.
    for i in range(1, len(parts), 2):
        sec_num = parts[i]
        sec_text = parts[i+1].strip()
        
        # Determine section type based on basic heuristics
        sec_type = "general"
        sec_lower = sec_text.lower()
        if "punished with" in sec_lower or "imprisonment" in sec_lower or "fine" in sec_lower:
            sec_type = "punishment"
        elif "means" in sec_lower or "denotes" in sec_lower:
            sec_type = "definition"
        elif "nothing is an offence" in sec_lower or "except" in sec_lower:
            sec_type = "exception"
            
        sections.append({
            "section_number": sec_num,
            "law_name": law_name,
            "section_type": sec_type,
            "text": f"[{law_name} | Section {sec_num}]\n{sec_text}"
        })
        
    logger.info(f"Parsed {len(sections)} sections from {law_name}")
    return sections

def run_ingest():
    client = get_qdrant_client()
    collection_name = "statutes"
    
    try:
        if client.collection_exists(collection_name):
            logger.info(f"Deleting old collection '{collection_name}'...")
            client.delete_collection(collection_name)
    except Exception as e:
        logger.warning(f"Error checking collection: {e}")

    # Files to process
    files_to_process = {
        "IPC": DATA_DIR / "ipc_law.txt",
        "BNS": DATA_DIR / "bns_law.txt",
        "BNSS": DATA_DIR / "bnss_law.txt",
        "BSA": DATA_DIR / "bsa_law.txt"
    }
    
    all_sections = []
    for law_name, file_path in files_to_process.items():
        all_sections.extend(parse_statute_file(file_path, law_name))

    if not all_sections:
        logger.error("No sections parsed!")
        return

    logger.info("Chunking texts...")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=150,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    
    chunks = []
    metadatas = []
    for sec in all_sections:
        sec_chunks = splitter.split_text(sec["text"])
        for chunk in sec_chunks:
            chunks.append(chunk)
            metadatas.append({
                "section_number": sec["section_number"],
                "law_name": sec["law_name"],
                "section_type": sec["section_type"]
            })

    logger.info(f"Created {len(chunks)} chunks. Ingesting into Qdrant...")
    
    from apps.config.settings import get_settings

    settings = get_settings()
    embeddings = get_embeddings(settings)
    
    # We use from_texts to initialize and add all data
    # Langchain handles chunking the ingestion into batches if it's too big
    QdrantVectorStore.from_texts(
        texts=chunks,
        embedding=embeddings,
        metadatas=metadatas,
        url=settings.qdrant_url,
        collection_name=collection_name
    )
    
    logger.info("Ingestion complete.")

if __name__ == "__main__":
    run_ingest()
