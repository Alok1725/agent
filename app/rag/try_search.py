"""See what search finds: python -m app.rag.try_search "your question" """

import sys

import psycopg

from app.config import Settings
from app.rag.embeddings import Embedder
from app.rag.store import hybrid_search, search


def show(title: str, chunks) -> None:
    print(f"  {title}")
    for chunk in chunks:
        print(f"    - {chunk.document} > {chunk.section}")


def main() -> None:
    question = " ".join(sys.argv[1:])
    if not question:
        raise SystemExit('Usage: python -m app.rag.try_search "your question"')

    vector = Embedder().embed_question(question)
    with psycopg.connect(Settings().database_url) as conn:
        show("meaning only:", search(conn, vector, limit=3))
        show("hybrid:", hybrid_search(conn, question, vector, limit=3))


if __name__ == "__main__":
    main()
