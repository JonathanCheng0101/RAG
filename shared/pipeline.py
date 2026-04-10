import time

from shared.config import settings
from shared.fetcher import fetch_citations
from shared.models import Citation, PipelineResult
from shared.openai_rag import ensure_openai_configured, synthesize_answer
from shared.retriever import KnowledgeBase, RetrievedChunk


def _source_summary(matches: list[RetrievedChunk]) -> str:
    locations = sorted({match.location for match in matches})
    return ", ".join(locations)


def run_rag_pipeline(query: str, knowledge_base: KnowledgeBase | None = None) -> PipelineResult:
    ensure_openai_configured()
    knowledge_base = knowledge_base or KnowledgeBase()
    timings_ms: dict[str, int] = {}

    start = time.perf_counter()
    matches = knowledge_base.search(query, top_k=settings.retrieval_top_k)
    timings_ms["vector_retrieval"] = int((time.perf_counter() - start) * 1000)

    if not matches:
        return PipelineResult(
            result=(
                "The retrieved documents do not contain enough information to answer this question."
            ),
            source="none",
            mode="openai",
            citations=[],
            timings_ms=timings_ms,
        )

    citations = [
        Citation(
            doc_id=match.doc_id,
            title=match.title,
            location=match.location,
            score=round(match.score, 4),
            snippet=match.text,
        )
        for match in matches
    ]

    # Fetch document content from the appropriate source.
    # Cloud docs: instant (already in index). On-prem docs: HTTP call with real latency.
    start = time.perf_counter()
    citations = fetch_citations(citations)
    timings_ms["document_fetch"] = int((time.perf_counter() - start) * 1000)

    start = time.perf_counter()
    answer = synthesize_answer(query, citations)
    timings_ms["llm_synthesis"] = int((time.perf_counter() - start) * 1000)

    return PipelineResult(
        result=answer,
        source=_source_summary(matches),
        mode="openai",
        citations=citations,
        timings_ms=timings_ms,
    )
