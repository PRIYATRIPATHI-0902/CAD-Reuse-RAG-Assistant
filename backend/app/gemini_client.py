"""
gemini_client.py
-----------------
Thin wrapper around the Gemini API (google-genai SDK) for:
  - embed_text() / embed_texts_batch()  -> vector embeddings
  - generate() -> LLM text generation for the RAG assistant

Model names come entirely from app.config (i.e. from your .env), so you can
point this at whatever embedding/generation model IDs are available on your
account without touching code.
"""

import time
from typing import List, Optional

from google import genai
from google.genai import types

from app import config

_client: Optional[genai.Client] = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add it to backend/.env before starting the server."
            )
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def embed_text(text: str, task_type: str = "RETRIEVAL_DOCUMENT", retries: int = 3) -> List[float]:
    """Embed a single piece of text. task_type should be RETRIEVAL_DOCUMENT for
    indexed CAD records and RETRIEVAL_QUERY for incoming user queries."""
    client = get_client()
    last_err = None
    for attempt in range(retries):
        try:
            resp = client.models.embed_content(
                model=config.GEMINI_EMBEDDING_MODEL,
                contents=text,
                config=types.EmbedContentConfig(task_type=task_type),
            )
            return list(resp.embeddings[0].values)
        except Exception as e:  # noqa: BLE001 - surface all API errors uniformly
            last_err = e
            wait = config.EMBEDDING_CALL_SLEEP_SECONDS * (attempt + 1)
            print(f"[gemini_client] embed_content failed (attempt {attempt + 1}/{retries}): {e}. Retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Embedding call failed after {retries} attempts: {last_err}")


def embed_texts_batch(texts: List[str], task_type: str = "RETRIEVAL_DOCUMENT") -> List[List[float]]:
    """Embed a list of texts one at a time, sleeping between calls to avoid
    hitting rate limits. This is intentionally NOT parallelized -- ingestion
    is a one-time / infrequent operation, so throughput is not a priority."""
    vectors = []
    for i, text in enumerate(texts):
        vectors.append(embed_text(text, task_type=task_type))
        print(f"[gemini_client] embedded {i + 1}/{len(texts)}")
        if i < len(texts) - 1:
            time.sleep(config.EMBEDDING_CALL_SLEEP_SECONDS)
    return vectors


def generate(prompt: str, system_instruction: Optional[str] = None, retries: int = 3) -> str:
    client = get_client()
    last_err = None
    gen_config = types.GenerateContentConfig(system_instruction=system_instruction) if system_instruction else None
    for attempt in range(retries):
        try:
            resp = client.models.generate_content(
                model=config.GEMINI_GENERATION_MODEL,
                contents=prompt,
                config=gen_config,
            )
            return (resp.text or "").strip()
        except Exception as e:  # noqa: BLE001
            last_err = e
            wait = 2 * (attempt + 1)
            print(f"[gemini_client] generate_content failed (attempt {attempt + 1}/{retries}): {e}. Retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Generation call failed after {retries} attempts: {last_err}")
