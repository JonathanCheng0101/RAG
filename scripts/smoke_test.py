import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from shared.openai_rag import ensure_openai_configured
from shared.pipeline import run_rag_pipeline
from shared.retriever import KnowledgeBase


def main() -> None:
    ensure_openai_configured()
    knowledge_base = KnowledgeBase()
    queries = [
        "What is the disaster recovery RTO for Project Atlas?",
        "Which regions are supported for production traffic?",
        "How long are audit logs retained?",
        "When should the on-call engineer page the database team?",
    ]

    print(f"Loaded {len(knowledge_base.documents)} documents and {len(knowledge_base.chunks)} chunks.")
    for query in queries:
        result = run_rag_pipeline(query, knowledge_base=knowledge_base)
        print(f"\nQuery: {query}")
        print(f"Answer: {result.result}")
        print(f"Mode: {result.mode}")
        print(f"Sources: {result.source}")
        print("Citations:")
        for citation in result.citations:
            print(
                f"  - {citation.title} ({citation.location}, score={citation.score:.4f})"
            )


if __name__ == "__main__":
    main()
