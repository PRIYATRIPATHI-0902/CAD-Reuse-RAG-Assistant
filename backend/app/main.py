import base64
import os
import re

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from app import config
from app.data_extract import load_slim_dataset
from app.gemini_client import embed_text
from app.geometry_similarity import find_wrl_path_for_part_id, rank_records
from app.ingest import build_index, index_exists
from app.rag_engine import chat_response, explain_geometry_results, explain_search_results
from app.schemas import (
    ChatRequest,
    GeometrySearchResponse,
    HealthResponse,
    IngestResponse,
    PartDetailResponse,
    SearchResponse,
    SearchResultItem,
    TextSearchRequest,
)
from app.thumbnail_generator import render_thumbnail
from app.vector_store import VectorStore
from app.wrl_parser import parse_wrl_bytes, parse_wrl_text

app = FastAPI(title="CAD Reuse RAG Assistant", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = VectorStore()


@app.on_event("startup")
def on_startup():
    # Reuse an existing index if one was already built; otherwise the app
    # still starts, but text search will 409 until POST /api/ingest is run.
    if index_exists():
        store.load()
        print(f"Loaded existing vector store with {len(store.metadata)} records.")
    else:
        print("No vector store found yet. Call POST /api/ingest to build it once.")


def _records_by_part_id():
    return {r["part_id"]: r for r in load_slim_dataset()}


THUMBNAIL_CACHE_DIR = os.path.join(config.VECTOR_STORE_DIR, "thumbnails")


def _thumbnail_cache_path(part_id: str) -> str:
    os.makedirs(THUMBNAIL_CACHE_DIR, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", part_id)
    return os.path.join(THUMBNAIL_CACHE_DIR, f"{safe_name}.png")


def _with_thumbnail_url(record: dict) -> dict:
    """Attach a thumbnail_url to a part's metadata dict if a matching WRL
    reference file exists on disk -- the frontend renders a placeholder icon
    when this is None. Non-mutating: returns a shallow copy."""
    record = dict(record)
    part_id = record.get("part_id")
    record["thumbnail_url"] = (
        f"/api/parts/{part_id}/thumbnail" if part_id and find_wrl_path_for_part_id(part_id) else None
    )
    return record


@app.get("/api/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        index_ready=store.is_ready(),
        record_count=len(store.metadata) if store.is_ready() else 0,
        embedding_model=config.GEMINI_EMBEDDING_MODEL,
        generation_model=config.GEMINI_GENERATION_MODEL,
    )


@app.post("/api/ingest", response_model=IngestResponse)
def ingest(force: bool = False):
    """One-time (or --force) build of the FAISS index from the CAD dataset.
    Safe to call repeatedly: if an index already exists and force=False,
    it's simply loaded from disk instead of re-embedding everything."""
    global store
    try:
        store = build_index(force=force)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}") from e

    return IngestResponse(
        status="ready",
        record_count=len(store.metadata),
        message="Vector store built/loaded successfully.",
    )


@app.post("/api/search/text", response_model=SearchResponse)
def search_text(req: TextSearchRequest):
    if not store.is_ready():
        raise HTTPException(
            status_code=409,
            detail="Vector store not built yet. Call POST /api/ingest first (one-time setup).",
        )
    try:
        query_vec = embed_text(req.query, task_type="RETRIEVAL_QUERY")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Embedding call failed: {e}") from e

    results = store.search(query_vec, top_k=req.top_k)
    assistant_message = explain_search_results(req.query, results)

    return SearchResponse(
        results=[
            SearchResultItem(similarity_pct=round(score * 100, 2), part=_with_thumbnail_url(record))
            for record, score in results
        ],
        assistant_message=assistant_message,
    )


@app.post("/api/chat", response_model=SearchResponse)
def chat(req: ChatRequest):
    if not store.is_ready():
        raise HTTPException(
            status_code=409,
            detail="Vector store not built yet. Call POST /api/ingest first (one-time setup).",
        )
    try:
        query_vec = embed_text(req.message, task_type="RETRIEVAL_QUERY")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Embedding call failed: {e}") from e

    results = store.search(query_vec, top_k=req.top_k)
    assistant_message = chat_response(req.message, req.history or [], results)

    return SearchResponse(
        results=[
            SearchResultItem(similarity_pct=round(score * 100, 2), part=_with_thumbnail_url(record))
            for record, score in results
        ],
        assistant_message=assistant_message,
    )


@app.post("/api/search/geometry", response_model=GeometrySearchResponse)
async def search_geometry(file: UploadFile = File(...)):
    if not file.filename.lower().endswith((".wrl", ".vrml")):
        raise HTTPException(status_code=400, detail="Please upload a .wrl or .vrml file.")

    content = await file.read()
    try:
        features = parse_wrl_bytes(content)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    records = load_slim_dataset()
    ranked = rank_records(features, records, top_k=5)

    features_summary = (
        f"Bounding box (sorted, in): {features.bbox_in} | Vertex count: {features.vertex_count} "
        f"| Face count: {features.face_count} | Diagonal (in): {features.diagonal_in}"
    )
    assistant_message = explain_geometry_results(ranked, features_summary)

    uploaded_thumbnail_b64 = None
    try:
        png_bytes = render_thumbnail(features.vertices_m, features.faces_idx)
        uploaded_thumbnail_b64 = base64.b64encode(png_bytes).decode("ascii")
    except Exception as e:  # noqa: BLE001 - thumbnail is a nice-to-have, never block the search on it
        print(f"[main] Could not render uploaded-file thumbnail: {e}")

    return GeometrySearchResponse(
        results=[SearchResultItem(similarity_pct=score, part=_with_thumbnail_url(record)) for record, score in ranked],
        assistant_message=assistant_message,
        parsed_features={
            "vertex_count": features.vertex_count,
            "face_count": features.face_count,
            "bbox_in_sorted": features.bbox_in,
            "bbox_in_raw_xyz": features.bbox_raw_in,
            "diagonal_in": features.diagonal_in,
            "volume_bbox_in3": features.volume_bbox_in3,
        },
        warnings=features.warnings,
        uploaded_thumbnail_base64=uploaded_thumbnail_b64,
    )


@app.get("/api/parts/{part_id}", response_model=PartDetailResponse)
def get_part(part_id: str):
    records = _records_by_part_id()
    record = records.get(part_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Part {part_id} not found.")
    return PartDetailResponse(part=record)


@app.get("/api/parts/{part_id}/thumbnail")
def get_part_thumbnail(part_id: str):
    """Serves a cached isometric preview PNG rendered from the part's
    reference WRL file (app.config.WRL_FILES_DIR). Rendered once and cached
    to disk on first request; subsequent requests are a plain file read."""
    cache_path = _thumbnail_cache_path(part_id)
    if os.path.exists(cache_path):
        return FileResponse(cache_path, media_type="image/png")

    wrl_path = find_wrl_path_for_part_id(part_id)
    if not wrl_path:
        raise HTTPException(
            status_code=404,
            detail=f"No reference WRL file found for {part_id} in WRL_FILES_DIR -- can't render a thumbnail.",
        )

    try:
        with open(wrl_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        features = parse_wrl_text(text)
        png_bytes = render_thumbnail(features.vertices_m, features.faces_idx)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Could not render thumbnail for {part_id}: {e}") from e

    with open(cache_path, "wb") as f:
        f.write(png_bytes)

    return Response(content=png_bytes, media_type="image/png")


@app.get("/api/parts/{part_id}/download")
def download_part(part_id: str):
    records = _records_by_part_id()
    record = records.get(part_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Part {part_id} not found.")

    raw_path = record.get("file_path", "")

    if not config.CAD_LIBRARY_ROOT:
        raise HTTPException(
            status_code=404,
            detail=(
                "CAD_LIBRARY_ROOT is not configured, so the source file can't be served "
                f"in this demo. Original recorded path: {raw_path}"
            ),
        )

    # The dataset stores Windows-style absolute paths (e.g. D:\CAD_LIBRARY\...).
    # We map everything after the library root onto CAD_LIBRARY_ROOT.
    normalized = raw_path.replace("\\", "/")
    marker = "CAD_LIBRARY/"
    if marker in normalized:
        relative = normalized.split(marker, 1)[1]
    else:
        relative = os.path.basename(normalized)

    local_path = os.path.join(config.CAD_LIBRARY_ROOT, relative)
    if not os.path.exists(local_path):
        raise HTTPException(status_code=404, detail=f"File not found on disk at {local_path}")

    return FileResponse(local_path, filename=record.get("file_name") or os.path.basename(local_path))
