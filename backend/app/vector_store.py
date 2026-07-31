"""
vector_store.py
----------------
Minimal FAISS wrapper. Embeddings are L2-normalized and indexed with
IndexFlatIP, so inner product == cosine similarity. Index + metadata are
persisted to disk so indexing only ever needs to run once (see ingest.py).
"""

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import faiss
import numpy as np

from app import config


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1e-8
    return vectors / norms


class VectorStore:
    def __init__(self):
        self.index: Optional[faiss.Index] = None
        self.metadata: List[Dict[str, Any]] = []
        self.dim: int = 0

    # ---------- build ----------
    def build(self, vectors: List[List[float]], metadata: List[Dict[str, Any]]) -> None:
        arr = np.array(vectors, dtype="float32")
        arr = _normalize(arr)
        self.dim = arr.shape[1]
        index = faiss.IndexFlatIP(self.dim)
        index.add(arr)
        self.index = index
        self.metadata = metadata

    # ---------- persistence ----------
    def save(self, index_path: str = config.FAISS_INDEX_PATH, metadata_path: str = config.METADATA_PATH) -> None:
        os.makedirs(os.path.dirname(index_path), exist_ok=True)
        faiss.write_index(self.index, index_path)
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, indent=2)

    def load(self, index_path: str = config.FAISS_INDEX_PATH, metadata_path: str = config.METADATA_PATH) -> bool:
        if not (os.path.exists(index_path) and os.path.exists(metadata_path)):
            return False
        self.index = faiss.read_index(index_path)
        with open(metadata_path, "r", encoding="utf-8") as f:
            self.metadata = json.load(f)
        self.dim = self.index.d
        return True

    def is_ready(self) -> bool:
        return self.index is not None and len(self.metadata) > 0

    # ---------- search ----------
    def search(self, query_vector: List[float], top_k: int = 5) -> List[Tuple[Dict[str, Any], float]]:
        if not self.is_ready():
            raise RuntimeError("Vector store not built/loaded yet.")
        q = np.array([query_vector], dtype="float32")
        q = _normalize(q)
        top_k = min(top_k, len(self.metadata))
        scores, indices = self.index.search(q, top_k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            results.append((self.metadata[idx], float(score)))
        return results


# Singleton used across the FastAPI app lifecycle
store = VectorStore()
