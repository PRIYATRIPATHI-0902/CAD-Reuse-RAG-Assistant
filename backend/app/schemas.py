from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    index_ready: bool
    record_count: int
    embedding_model: str
    generation_model: str


class IngestResponse(BaseModel):
    status: str
    record_count: int
    message: str


class TextSearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=25)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: Optional[List[Dict[str, str]]] = Field(
        default=None, description="Optional prior turns: [{role: 'user'|'assistant', content: '...'}]"
    )
    top_k: int = Field(5, ge=1, le=25)


class SearchResultItem(BaseModel):
    similarity_pct: float
    part: Dict[str, Any]


class SearchResponse(BaseModel):
    results: List[SearchResultItem]
    assistant_message: str


class GeometrySearchResponse(BaseModel):
    results: List[SearchResultItem]
    assistant_message: str
    parsed_features: Dict[str, Any]
    warnings: List[str] = []
    uploaded_thumbnail_base64: Optional[str] = None


class PartDetailResponse(BaseModel):
    part: Dict[str, Any]
