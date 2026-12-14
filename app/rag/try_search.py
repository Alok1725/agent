"""See what search finds: python -m app.rag.try_search "your question" """

import sys

import psycopg

from app.config import Settings
from app.rag.embeddings import Embedder
from app.rag.store import search


def main() -> None:
    question = " ".join(sys.argv[1:])
    if not question:
        raise SystemExit('Usage: python -m app.rag.try_search "your question"')

    with psycopg.connect(Settings().database_url) as conn:
        for chunk in search(conn, Embedder().embed_question(question), limit=3):
            print(f"- {chunk.document} > {chunk.section}: {chunk.text[:80]}...")


if __name__ == "__main__":
    main()
