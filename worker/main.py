import shared.db as db
from shared.pipeline import run_rag_pipeline
from shared.retriever import KnowledgeBase
from shared.store import RedisStore

store = RedisStore()
knowledge_base = KnowledgeBase()


def main() -> None:
    # Ensure DB schema exists — worker may start independently of the API
    db.init_db()
    knowledge_base._ensure_semantic_index()

    while True:
        job = store.pop_job()
        if job is None:
            continue

        try:
            store.set_processing(job.request_id)
            result = run_rag_pipeline(job.query, knowledge_base=knowledge_base)
            store.set_completed(job.request_id, job.query, result)
        except Exception as exc:
            store.set_failed(job.request_id, str(exc))


if __name__ == "__main__":
    main()
