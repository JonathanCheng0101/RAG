from functools import lru_cache

from openai import OpenAI

from shared.config import settings
from shared.models import Citation


def ensure_openai_configured() -> None:
    if not settings.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not configured. Copy .env.example to .env and fill in your OpenAI key."
        )


@lru_cache(maxsize=1)
def get_openai_client() -> OpenAI:
    ensure_openai_configured()
    return OpenAI(api_key=settings.openai_api_key)


def embed_texts(texts: list[str]) -> list[list[float]]:
    response = get_openai_client().embeddings.create(
        model=settings.openai_embedding_model,
        input=texts,
        encoding_format="float",
    )
    return [item.embedding for item in response.data]


def synthesize_answer(query: str, citations: list[Citation]) -> str:
    ensure_openai_configured()
    context_blocks = []
    for index, citation in enumerate(citations[: settings.openai_max_context_chunks], start=1):
        context_blocks.append(
            "\n".join(
                [
                    f"[Document {index}]",
                    f"Title: {citation.title}",
                    f"Location: {citation.location}",
                    f"Snippet: {citation.snippet}",
                ]
            )
        )

    response = get_openai_client().responses.create(
        model=settings.openai_model,
        instructions=(
            "You are a retrieval-augmented QA assistant. "
            "Answer using only the provided document excerpts. "
            "If the answer is not supported by the excerpts, say that the documents do not contain enough information. "
            "Answer in the same language as the user's question."
        ),
        input=(
            f"User question:\n{query}\n\n"
            "Retrieved context:\n"
            + "\n\n".join(context_blocks)
            + "\n\nWrite a concise answer grounded in the retrieved context."
        ),
    )
    return response.output_text.strip()
