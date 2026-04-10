"""On-premises document service simulator.

In a real enterprise environment this would be an internal API sitting behind
a VPN or a service mesh — unreachable from the public internet, served over
a slower internal network compared to cloud object storage.

This simulator models that reality by:
  1. Serving only documents tagged  location: onprem
  2. Injecting configurable artificial latency on every fetch request
     (default 300–1200 ms, tunable via env vars)

The latency is intentionally random within a range so that load-test results
show realistic variance rather than a fixed delay.
"""

import os
import random
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException

DOCUMENT_DIR = Path(os.getenv("DOCUMENT_DIR", "data/documents"))
LATENCY_MIN  = float(os.getenv("ONPREM_LATENCY_MIN", "0.3"))   # seconds
LATENCY_MAX  = float(os.getenv("ONPREM_LATENCY_MAX", "1.2"))   # seconds

app = FastAPI(title="On-Prem Document Service")


def _load_onprem_docs() -> dict[str, str]:
    """Index every markdown file whose frontmatter declares location: onprem."""
    docs: dict[str, str] = {}
    if not DOCUMENT_DIR.exists():
        return docs
    for path in sorted(DOCUMENT_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        for line in raw.splitlines():
            stripped = line.strip().lower()
            if not stripped:
                break  # end of frontmatter
            if stripped.startswith("location:"):
                location = stripped.split(":", 1)[1].strip()
                if location == "onprem":
                    docs[path.stem] = raw
                break
    return docs


_docs = _load_onprem_docs()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "doc_count": len(_docs),
        "latency_range_s": [LATENCY_MIN, LATENCY_MAX],
    }


@app.get("/fetch/{doc_id}")
def fetch_document(doc_id: str) -> dict:
    """Fetch a document with simulated on-prem network latency."""
    if doc_id not in _docs:
        raise HTTPException(
            status_code=404,
            detail=f"Document '{doc_id}' not found in on-prem store.",
        )

    # Simulate internal network / legacy storage latency
    latency = random.uniform(LATENCY_MIN, LATENCY_MAX)
    time.sleep(latency)

    return {
        "doc_id": doc_id,
        "content": _docs[doc_id],
        "simulated_latency_s": round(latency, 3),
    }


@app.get("/documents")
def list_documents() -> dict:
    return {"doc_ids": list(_docs.keys()), "count": len(_docs)}
