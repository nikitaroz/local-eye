from datetime import datetime
from typing import Any

from pydantic import BaseModel


class RetrievalDebugResponse(BaseModel):
    request_id: str
    question: str
    filters: dict[str, Any]
    lexical_results: list[dict[str, Any]]
    vector_results: list[dict[str, Any]]
    fused_results: list[dict[str, Any]]
    selected_context: list[dict[str, Any]]
    timings_ms: dict[str, Any]
    created_at: datetime
