"""Save chunks in Postgres and find the ones closest in meaning to a question."""

import psycopg

from app.rag.chunking import Chunk


def create_schema(conn: psycopg.Connection, dimensions: int) -> None:
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # A column type can't be a query parameter, so force the value to be an integer.
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS policy_chunks (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            document text NOT NULL,
            section text NOT NULL,
            content text NOT NULL,
            embedding vector({int(dimensions)}) NOT NULL
        )
        """
    )


def replace_chunks(conn: psycopg.Connection, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    """Swap in a new set of chunks. If anything fails, the old set stays."""
    with conn.transaction(), conn.cursor() as cursor:
        cursor.execute("DELETE FROM policy_chunks")
        cursor.executemany(
            "INSERT INTO policy_chunks (document, section, content, embedding) "
            "VALUES (%s, %s, %s, %s::vector)",
            [
                # pgvector reads the text form "[1, 2, 3]".
                (chunk.document, chunk.section, chunk.text, str(vector))
                for chunk, vector in zip(chunks, vectors, strict=True)
            ],
        )


def search(conn: psycopg.Connection, query_vector: list[float], limit: int = 4) -> list[Chunk]:
    # <=> is cosine distance: smaller means closer in meaning. With a few dozen
    # rows Postgres compares every one, so no vector index is needed yet.
    rows = conn.execute(
        "SELECT document, section, content FROM policy_chunks "
        "ORDER BY embedding <=> %s::vector LIMIT %s",
        (str(query_vector), limit),
    ).fetchall()
    return [Chunk(*row) for row in rows]


def hybrid_search(
    conn: psycopg.Connection, question: str, query_vector: list[float], limit: int = 4
) -> list[Chunk]:
    return search(conn, query_vector, limit)
