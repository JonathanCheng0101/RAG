from typing import Literal

from pydantic import BaseModel, Field


RequestState = Literal["queued", "processing", "completed", "failed"]


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)


class QueryResponse(BaseModel):
    request_id: str
    status: RequestState
    cached: bool = False
    result: str | None = None
    source: str | None = None
    mode: str = "local"
    citations: list[dict] = Field(default_factory=list)
    timings_ms: dict[str, int] = Field(default_factory=dict)


class StoredJob(BaseModel):
    request_id: str
    query: str


class RequestRecord(BaseModel):
    request_id: str
    query: str
    status: RequestState
    created_at: float
    updated_at: float
    cached: bool = False
    result: str | None = None
    source: str | None = None
    mode: str = "local"
    citations: list[dict] = Field(default_factory=list)
    timings_ms: dict[str, int] = Field(default_factory=dict)


class Citation(BaseModel):
    doc_id: str
    title: str
    location: str
    score: float
    snippet: str


class PipelineResult(BaseModel):
    result: str
    source: str
    mode: str = "local"
    citations: list[Citation] = Field(default_factory=list)
    timings_ms: dict[str, int] = Field(default_factory=dict)
