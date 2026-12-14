"""Load the policy documents into the database: python -m app.rag.ingest"""

from pathlib import Path

import psycopg

from app.config import Settings
from app.rag.chunking import load_chunks
from app.rag.embeddings import Embedder
from app.rag.store import create_schema, replace_chunks

POLICIES = Path(__file__).parents[2] / "data" / "policies"


def main() -> None:
    chunks = load_chunks(POLICIES)
    if not chunks:
        raise SystemExit(f"No policy documents found in {POLICIES}")
    vectors = Embedder().embed_chunks(chunks)

    with psycopg.connect(Settings().database_url, autocommit=True) as conn:
        create_schema(conn, dimensions=len(vectors[0]))
        replace_chunks(conn, chunks, vectors)
    print(f"Stored {len(chunks)} chunks.")


if __name__ == "__main__":
    main()
