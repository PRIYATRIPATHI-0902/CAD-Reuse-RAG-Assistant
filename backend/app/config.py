import os
from dotenv import load_dotenv

# Load .env from the backend project root (one level up from app/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
GEMINI_GENERATION_MODEL = os.getenv("GEMINI_GENERATION_MODEL", "gemini-3.1-flash-lite")

# Delay (seconds) inserted between consecutive embedding API calls during
# batch ingestion, to stay under free-tier / low-tier rate limits.
EMBEDDING_CALL_SLEEP_SECONDS = float(os.getenv("EMBEDDING_CALL_SLEEP_SECONDS", "2"))

# Number of results returned by default from retrieval endpoints.
DEFAULT_TOP_K = int(os.getenv("DEFAULT_TOP_K", "5"))

# Optional: root folder where actual CAD files (.SLDPRT etc.) live on disk,
# used only by the /api/parts/{id}/download endpoint. The dummy dataset's
# FilePath values (e.g. D:\CAD_LIBRARY\...) are Windows paths from the
# source system and won't exist in this environment -- point this at your
# real CAD library mount to enable real downloads.
CAD_LIBRARY_ROOT = os.getenv("CAD_LIBRARY_ROOT", "")

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(APP_DIR, "data")
VECTOR_STORE_DIR = os.path.join(APP_DIR, "vector_store")
RAW_JSON_PATH = os.path.join(DATA_DIR, "cad_parts_dummy_database_100.json")
SLIM_JSON_PATH = os.path.join(DATA_DIR, "slim_parts.json")
FAISS_INDEX_PATH = os.path.join(VECTOR_STORE_DIR, "faiss.index")
METADATA_PATH = os.path.join(VECTOR_STORE_DIR, "metadata.json")
BUILD_INFO_PATH = os.path.join(VECTOR_STORE_DIR, "build_info.json")

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
