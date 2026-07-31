"""
ingest.py
---------
Builds the FAISS vector store from the CAD metadata dataset. This calls the
Gemini embedding API once per part (with a sleep between calls to respect
rate limits) and is meant to run ONE TIME. Once faiss.index + metadata.json
exist in app/vector_store/, both the API endpoint and CLI entrypoint will
reuse them instead of re-embedding, unless --force is passed.

Usage:
    python -m app.ingest            # build only if no index exists yet
    python -m app.ingest --force    # rebuild from scratch
"""

import argparse
import json
import os
import sys
import time

from app import config
from app.data_extract import load_slim_dataset
from app.gemini_client import embed_texts_batch
from app.vector_store import VectorStore


def _record_text_for_embedding(record: dict) -> str:
    """RagText is already a well-formed natural-language summary generated
    at extraction time -- it's the primary embedding input. We prepend the
    category/material/part id so short queries like "SS304 bracket" still
    match strongly even if RagText phrases it differently."""
    parts = [
        record.get("part_id", ""),
        record.get("category", ""),
        record.get("material", ""),
        record.get("rag_text", ""),
    ]
    return " | ".join(p for p in parts if p)


def index_exists() -> bool:
    return os.path.exists(config.FAISS_INDEX_PATH) and os.path.exists(config.METADATA_PATH)


def build_index(force: bool = False) -> VectorStore:
    store = VectorStore()

    if not force and index_exists():
        print("Existing vector store found -- loading from disk (use --force to rebuild).")
        store.load()
        return store

    print("Loading slim CAD dataset...")
    records = load_slim_dataset()
    print(f"{len(records)} records to embed.")

    texts = [_record_text_for_embedding(r) for r in records]

    started = time.time()
    vectors = embed_texts_batch(texts, task_type="RETRIEVAL_DOCUMENT")
    elapsed = time.time() - started
    print(f"Embedded {len(vectors)} records in {elapsed:.1f}s.")

    store.build(vectors, records)
    store.save()

    with open(config.BUILD_INFO_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "record_count": len(records),
                "embedding_model": config.GEMINI_EMBEDDING_MODEL,
                "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
            f,
            indent=2,
        )

    print(f"Vector store saved to {config.VECTOR_STORE_DIR}")
    return store


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Rebuild the index even if one already exists")
    args = parser.parse_args()

    try:
        build_index(force=args.force)
    except Exception as e:  # noqa: BLE001
        print(f"Ingestion failed: {e}", file=sys.stderr)
        sys.exit(1)
