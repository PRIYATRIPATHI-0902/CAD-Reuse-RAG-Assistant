# CAD Reuse RAG Assistant

An AI-powered Retrieval-Augmented Generation (RAG) application that helps engineers find
**existing, reusable CAD models** instead of designing new ones from scratch — via either a
**natural-language chat search** or a **WRL/VRML geometry upload search**.

📄 **[UI/UX Case Study](docs/UX_CASE_STUDY.md)** — design process, decisions, and rationale
🎥 *(optional: add a link to a live demo or short video walkthrough here)*

- **Backend:** Python + FastAPI + FAISS + Gemini (embeddings + generation)
- **Frontend:** React (Vite) — two-mode UI: chat search & geometry search
- **Knowledge base:** `cad_parts_dummy_database_100.json` (100 CAD parts, pre-loaded)

## Screenshots

| Natural language search | Geometry search (WRL upload) |
|---|---|
| ![Natural language search](docs/screenshots/ui_chat_search.png) | ![Geometry search](docs/screenshots/ui_geometry_search.png) |

| Part detail modal |
|---|
| ![Part detail modal](docs/screenshots/ui_part_detail_modal.png) |

---

## 1. Project layout

```
rag-cad-assistant/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app / API routes
│   │   ├── config.py            # env-driven configuration
│   │   ├── data_extract.py      # reduces raw JSON -> slim_parts.json
│   │   ├── ingest.py            # one-time embedding + FAISS index build
│   │   ├── gemini_client.py     # Gemini embedding + generation wrapper
│   │   ├── vector_store.py      # FAISS wrapper (save/load/search)
│   │   ├── wrl_parser.py        # VRML/WRL geometry feature extraction
│   │   ├── geometry_similarity.py
│   │   ├── rag_engine.py        # prompt building + RAG explanations
│   │   ├── schemas.py           # Pydantic request/response models
│   │   └── data/
│   │       └── cad_parts_dummy_database_100.json   # your metadata DB
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── api.js
    │   ├── index.css
    │   └── components/
    │       ├── ChatSearch.jsx
    │       ├── GeometrySearch.jsx
    │       ├── ResultCard.jsx
    │       └── PartDetailModal.jsx
    ├── index.html
    ├── vite.config.js
    └── package.json
```

The full raw JSON (~98k lines, includes per-feature dimension trees) is kept as the source of
truth in `backend/app/data/`. On first run, `data_extract.py` automatically reduces it to a slim,
RAG-ready `slim_parts.json` (material, gauge, dimensions, hole pattern, classification, and the
dataset's pre-built `RagText` summary per part). You don't need to run this manually — it's called
the first time anything asks for the dataset.

---

## 2. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# then edit .env and set:
#   GEMINI_API_KEY=your_key_here
```

Your `.env` should look like:

```
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_EMBEDDING_MODEL=gemini-embedding-2
GEMINI_GENERATION_MODEL=gemini-3.1-flash-lite
EMBEDDING_CALL_SLEEP_SECONDS=2
DEFAULT_TOP_K=5
CAD_LIBRARY_ROOT=
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

> **Note on model IDs:** `GEMINI_EMBEDDING_MODEL` / `GEMINI_GENERATION_MODEL` are read purely from
> `.env` — nothing is hardcoded in the code. If the model name you listed isn't the exact string
> your API key has access to, just correct it in `.env`; no code changes needed.

Start the API:

```bash
uvicorn app.main:app --reload --port 8000
```

### Build the vector index (one-time)

The index is **not** built automatically on server start (so you don't accidentally burn API
calls). Build it once, either from the UI ("Build index" button in the header) or directly:

```bash
curl -X POST "http://localhost:8000/api/ingest"
```

This embeds all 100 records via the Gemini embedding API, with a **2-second sleep between calls**
(configurable via `EMBEDDING_CALL_SLEEP_SECONDS`) to stay under rate limits — so it takes roughly
3-4 minutes for 100 records. The resulting FAISS index + metadata are written to
`backend/app/vector_store/` (`faiss.index`, `metadata.json`, `build_info.json`).

**Subsequent server starts automatically reuse this saved index** — no re-embedding happens unless
you call `POST /api/ingest?force=true`.

---

## 3. Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Open the printed URL (default `http://localhost:5173`). The Vite dev server proxies `/api/*` to
the backend on `http://localhost:8000` (see `vite.config.js`) — no CORS setup needed in dev beyond
what's already in `backend/.env`.

For a production build:

```bash
npm run build     # outputs static files to frontend/dist/
```

Serve `frontend/dist/` with any static host, and point it at your deployed backend (update the API
base URL / reverse proxy accordingly).

---

## 4. Using the app

### Natural language search
Type a request like:
> "I need a 40-inch stiffener made of SS304 with 18 GA thickness."

The backend embeds the query, retrieves the top-K most similar parts from FAISS, and asks Gemini
to recommend the best match plus close alternatives, explaining *why* each was picked — grounded
only in the retrieved metadata (no invented parts/dimensions).

### Geometry search (WRL upload)
Upload a `.wrl` / `.vrml` export of an existing model. The backend parses vertex coordinates and
face indices to compute a bounding box, vertex count, and face count, then ranks every part in the
repository by geometric similarity (orientation-independent — bounding box dimensions are sorted,
not axis-matched). This does not require Gemini for the ranking itself; Gemini is only used to
write the natural-language explanation of the results.

> Geometry comparison assumes WRL coordinates are in **meters** (the VRML/SolidWorks-export
> default) and converts to inches to match the dataset. If your exports use different units,
> adjust `METERS_TO_INCHES` handling in `backend/app/wrl_parser.py`.

### Viewing / downloading a part
Every result card has "View details" (full metadata modal, including size configuration
variants) and "Open / Download". The dummy dataset's `FilePath` values are Windows paths from the
original export system (e.g. `D:\CAD_LIBRARY\...`) and won't exist on this server by default — set
`CAD_LIBRARY_ROOT` in `.env` to a real mounted CAD library folder to enable actual file downloads;
otherwise the endpoint returns the recorded path as metadata instead of a 404 file.

---

## 5. Re-running ingestion after data changes

If you replace `backend/app/data/cad_parts_dummy_database_100.json` with a new export:

```bash
cd backend
rm app/data/slim_parts.json        # force re-extraction of the slim dataset
python -m app.ingest --force       # force full re-embedding + index rebuild
```

or call `POST /api/ingest?force=true`.

---

## 6. API reference (quick)

| Method | Path                      | Purpose                                     |
|--------|---------------------------|----------------------------------------------|
| GET    | `/api/health`             | Index status, record count, model names      |
| POST   | `/api/ingest?force=bool`  | Build/rebuild the FAISS index (one-time)      |
| POST   | `/api/search/text`        | `{query, top_k}` → ranked matches + explanation |
| POST   | `/api/chat`                | `{message, history, top_k}` → conversational RAG turn |
| POST   | `/api/search/geometry`    | multipart `.wrl` upload → geometric matches   |
| GET    | `/api/parts/{part_id}`    | Full slim metadata for one part               |
| GET    | `/api/parts/{part_id}/download` | Serves file if `CAD_LIBRARY_ROOT` is set |

Interactive Swagger docs are available at `http://localhost:8000/docs` once the backend is
running.

---

## 7. Notes / things you may want to tune

- **Fields dropped from the raw JSON:** the full `FeatureTree` (per-feature sketch dimensions —
  the bulk of the raw file's size) is not carried into `slim_parts.json`. Everything used for
  search/display (material, gauge, bounding box, hole pattern, classification, config/length
  variants, `RagText`) is preserved. Re-open the raw JSON by `PartId` if you need feature-level
  detail later.
- **Similarity scoring for geometry search** is a weighted blend of bounding-box ratio (50%),
  diagonal length ratio (15%), vertex-count ratio (20%), and face-count ratio (15%) — tune weights
  in `geometry_similarity.py` if your parts skew toward very thin/flat sheet-metal shapes where
  bounding box dominates.
- **Rate limiting:** all embedding calls (ingestion) sleep `EMBEDDING_CALL_SLEEP_SECONDS` between
  requests, with retry/backoff on failure in `gemini_client.py`.
