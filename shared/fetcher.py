"""Document content fetcher.

Routes each citation to the right storage backend:
  - location == "cloud"  → already indexed locally, no extra network hop
  - location == "onprem" → HTTP call to the on-prem simulator service

This simulates a real enterprise hybrid environment where some documents
live in fast cloud object storage and others sit behind a slower internal
service (VPN, legacy NFS, internal API gateway, etc.).
"""

import httpx

from shared.config import settings
from shared.models import Citation


def fetch_citations(citations: list[Citation]) -> list[Citation]:
    """Return citations enriched with content from the appropriate source."""
    return [_enrich(c) for c in citations]


def _enrich(citation: Citation) -> Citation:
    if citation.location != "onprem":
        # Cloud path: content already available from the vector index snapshot.
        # No extra network call — reflects real-world cloud object storage speed.
        return citation

    # On-prem path: fetch from the internal document service.
    # In production this would be an internal API behind a VPN or service mesh.
    content = _fetch_onprem(citation.doc_id, fallback=citation.snippet)
    return citation.model_copy(update={"snippet": content})


def _fetch_onprem(doc_id: str, fallback: str) -> str:
    try:
        response = httpx.get(
            f"{settings.onprem_service_url}/fetch/{doc_id}",
            timeout=15.0,
        )
        response.raise_for_status()
        raw: str = response.json().get("content", fallback)
        # Strip frontmatter lines and normalise whitespace
        body = " ".join(
            line for line in raw.splitlines()
            if not line.strip().lower().startswith(("title:", "location:"))
        ).split()
        return " ".join(body)[:600]
    except Exception:
        # Graceful degradation: fall back to the snippet from vector search
        return fallback
