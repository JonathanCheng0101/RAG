from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

import shared.db as db
from shared.config import settings
from shared.models import QueryRequest
from shared.openai_rag import ensure_openai_configured
from shared.pipeline import run_rag_pipeline
from shared.retriever import KnowledgeBase
from shared.store import RedisStore

app = FastAPI(title="Minimal RAG API")
store = RedisStore()
knowledge_base = KnowledgeBase()
static_dir = Path(__file__).resolve().parent / "static"


@app.on_event("startup")
def validate_openai_setup() -> None:
    ensure_openai_configured()
    db.init_db()
    knowledge_base._ensure_semantic_index()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(static_dir / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/queries")
def submit_query(payload: QueryRequest) -> dict:
    response = store.create_request(payload.query)
    return response.model_dump()


@app.post("/ask")
def ask_question(payload: QueryRequest) -> dict:
    result = run_rag_pipeline(payload.query, knowledge_base=knowledge_base)
    return {
        "query": payload.query,
        "result": result.result,
        "source": result.source,
        "mode": result.mode,
        "redis_used": False,
        "top_k_requested": settings.retrieval_top_k,
        "retrieved_chunk_count": len(result.citations),
        "top_k_chunks": [citation.model_dump() for citation in result.citations],
        "citations": [citation.model_dump() for citation in result.citations],
        "timings_ms": result.timings_ms,
    }


@app.get("/queries/{request_id}")
def get_query(request_id: str) -> dict:
    record = store.get_request(request_id)
    if record is None:
        raise HTTPException(status_code=404, detail="request not found")
    return record.model_dump()


@app.get("/metrics/summary")
def metrics_summary() -> dict:
    return {
        "queue_length": store.queue_length(),
        "request_counts": store.request_counts(),
    }


@app.get("/metrics/analytics")
def metrics_analytics() -> dict:
    return db.get_analytics()


@app.get("/documents")
def list_documents() -> dict:
    return {
        "document_count": len(knowledge_base.documents),
        "chunk_count": len(knowledge_base.chunks),
        "documents": [
            {
                "doc_id": document.doc_id,
                "title": document.title,
                "location": document.location,
                "path": document.path,
            }
            for document in knowledge_base.documents
        ],
    }
