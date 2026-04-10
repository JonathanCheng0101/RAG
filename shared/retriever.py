import math
import re
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

import faiss
import numpy as np

from shared.config import settings
from shared.openai_rag import embed_texts, ensure_openai_configured


TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "does",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "what",
    "when",
    "while",
    "why",
    "with",
}


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    location: str
    path: str
    content: str


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    title: str
    location: str
    text: str
    title_terms: frozenset[str]
    tf: dict[str, float]
    norm: float
    embedding: list[float] | None = None


@dataclass(frozen=True)
class RetrievedChunk:
    doc_id: str
    title: str
    location: str
    text: str
    snippet: str
    score: float


def tokenize_text(text: str) -> list[str]:
    return [token for token in TOKEN_PATTERN.findall(text.lower()) if token not in STOPWORDS]


def _normalize_text(text: str) -> str:
    return " ".join(text.split())


def _snippet(text: str, max_chars: int = 180) -> str:
    normalized = _normalize_text(text)
    return normalized if len(normalized) <= max_chars else f"{normalized[: max_chars - 3]}..."


def _chunk_document(content: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"\n\s*\n", content) if part.strip()]
    return parts or [content.strip()]


def _parse_document(path: Path) -> Document:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()

    title = path.stem.replace("-", " ").title()
    location = "cloud"
    body_start = 0

    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            body_start = index + 1
            break
        if stripped.lower().startswith("title:"):
            title = stripped.split(":", 1)[1].strip()
        elif stripped.lower().startswith("location:"):
            location = stripped.split(":", 1)[1].strip().lower()

    content = "\n".join(lines[body_start:]).strip()
    return Document(
        doc_id=path.stem,
        title=title,
        location=location,
        path=str(path).replace("\\", "/"),
        content=content,
    )


class KnowledgeBase:
    def __init__(self, document_dir: str | None = None) -> None:
        self.document_dir = Path(document_dir or settings.document_dir)
        self.documents = self._load_documents()
        self.chunks = self._build_chunks()
        self.idf = self._build_idf()
        self.semantic_index_ready = False
        self.faiss_index: faiss.IndexFlatIP | None = None

    def search(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        top_k = top_k or settings.retrieval_top_k
        if not self.chunks:
            return []

        query_tokens = tokenize_text(query)
        semantic_scores = self._semantic_scores(query, top_k=top_k)
        if not semantic_scores:
            return []

        query_counts = Counter(query_tokens)
        query_vector = {
            token: float(query_counts[token]) * self.idf.get(token, 0.0)
            for token in query_counts
            if token in self.idf
        }
        query_norm = math.sqrt(sum(weight * weight for weight in query_vector.values())) if query_vector else 0.0

        scored: list[RetrievedChunk] = []
        for index, chunk in enumerate(self.chunks):
            if index not in semantic_scores:
                continue

            score = semantic_scores[index]
            lexical_score = self._lexical_score(chunk, query_vector, query_norm)
            if lexical_score > 0:
                score += lexical_score * 0.15
            title_overlap = len(set(query_vector) & set(chunk.title_terms))
            score += title_overlap * 0.08
            if score < settings.min_retrieval_score:
                continue

            scored.append(RetrievedChunk(
                doc_id=chunk.doc_id,
                title=chunk.title,
                location=chunk.location,
                text=chunk.text,
                snippet=_snippet(chunk.text),
                score=score,
            ))

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]

    def _lexical_score(
        self,
        chunk: Chunk,
        query_vector: dict[str, float],
        query_norm: float,
    ) -> float:
        numerator = 0.0
        for token, query_weight in query_vector.items():
            numerator += query_weight * chunk.tf.get(token, 0.0)

        if numerator <= 0 or chunk.norm == 0 or query_norm == 0:
            return 0.0

        return numerator / (query_norm * chunk.norm)

    def _semantic_scores(self, query: str, top_k: int) -> dict[int, float]:
        self._ensure_semantic_index()
        if not self.semantic_index_ready or self.faiss_index is None:
            return {}

        query_vec = np.array([embed_texts([query])[0]], dtype=np.float32)
        faiss.normalize_L2(query_vec)

        k = min(len(self.chunks), max(50, top_k * 5))
        scores, indices = self.faiss_index.search(query_vec, k)

        return {
            int(idx): float(score)
            for idx, score in zip(indices[0], scores[0])
            if idx >= 0 and score > 0
        }

    def _ensure_semantic_index(self) -> None:
        if self.semantic_index_ready:
            return

        if not self.chunks:
            self.semantic_index_ready = True
            return

        ensure_openai_configured()
        embeddings = embed_texts(
            [f"{chunk.title}\n\n{chunk.text}" for chunk in self.chunks]
        )
        self.chunks = [
            replace(chunk, embedding=embedding)
            for chunk, embedding in zip(self.chunks, embeddings, strict=True)
        ]

        # Build FAISS index — normalize_L2 + IndexFlatIP = cosine similarity
        matrix = np.array(embeddings, dtype=np.float32)
        faiss.normalize_L2(matrix)
        self.faiss_index = faiss.IndexFlatIP(matrix.shape[1])
        self.faiss_index.add(matrix)
        self.semantic_index_ready = True

    def _load_documents(self) -> list[Document]:
        if not self.document_dir.exists():
            return []
        return [
            _parse_document(path)
            for path in sorted(self.document_dir.rglob("*.md"))
        ]

    def _build_chunks(self) -> list[Chunk]:
        chunks: list[Chunk] = []
        for document in self.documents:
            for part in _chunk_document(document.content):
                tokens = tokenize_text(part)
                if not tokens:
                    continue
                counts = Counter(tokens)
                tf = {token: 1.0 + math.log(count) for token, count in counts.items()}
                norm = math.sqrt(sum(weight * weight for weight in tf.values()))
                chunks.append(
                    Chunk(
                        doc_id=document.doc_id,
                        title=document.title,
                        location=document.location,
                        text=_normalize_text(part),
                        title_terms=frozenset(tokenize_text(document.title)),
                        tf=tf,
                        norm=norm,
                    )
                )
        return chunks

    def _build_idf(self) -> dict[str, float]:
        doc_freq: Counter[str] = Counter()
        for chunk in self.chunks:
            doc_freq.update(chunk.tf.keys())

        chunk_count = len(self.chunks)
        return {
            token: 1.0 + math.log((1 + chunk_count) / (1 + frequency))
            for token, frequency in doc_freq.items()
        }
