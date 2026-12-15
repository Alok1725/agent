"""Save chunks in Postgres and find the ones closest in meaning to a question."""

import re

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
    # Keyword search index: Postgres keeps a searchable list of the stemmed words in
    # each chunk, updated automatically. ADD COLUMN IF NOT EXISTS also upgrades a
    # table created before keyword search existed.
    conn.execute(
        """
        ALTER TABLE policy_chunks ADD COLUMN IF NOT EXISTS fts tsvector
        GENERATED ALWAYS AS (
            to_tsvector('english', document || ' ' || section || ' ' || content)
        ) STORED
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS policy_chunks_fts ON policy_chunks USING gin (fts)")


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


# Each search contributes its best CANDIDATES results; a result scores 1 / (K + rank)
# in each list it appears in, and the scores are added (Reciprocal Rank Fusion).
CANDIDATES = 20
K = 60

HYBRID_SQL = """
WITH q AS (
    SELECT websearch_to_tsquery('english', %(terms)s) AS tsq, %(vector)s::vector AS v
),
by_meaning AS (
    SELECT id, row_number() OVER (ORDER BY embedding <=> q.v) AS rank
    FROM policy_chunks, q
    ORDER BY embedding <=> q.v
    LIMIT %(candidates)s
),
by_keyword AS (
    SELECT id, row_number() OVER (ORDER BY ts_rank_cd(fts, q.tsq) DESC) AS rank
    FROM policy_chunks, q
    WHERE fts @@ q.tsq
    ORDER BY ts_rank_cd(fts, q.tsq) DESC
    LIMIT %(candidates)s
)
SELECT c.document, c.section, c.content
FROM policy_chunks c
LEFT JOIN by_meaning m ON m.id = c.id
LEFT JOIN by_keyword k ON k.id = c.id
WHERE m.id IS NOT NULL OR k.id IS NOT NULL
ORDER BY coalesce(1.0 / (%(k)s + m.rank), 0) + coalesce(1.0 / (%(k)s + k.rank), 0) DESC, c.id
LIMIT %(limit)s
"""


def hybrid_search(
    conn: psycopg.Connection, question: str, query_vector: list[float], limit: int = 4
) -> list[Chunk]:
    """Combine search by meaning with search by exact words."""
    # websearch_to_tsquery ANDs plain words, which would match nothing for a whole
    # sentence. Joining the words with "or" keeps any chunk that has some of them,
    # and the ranking puts the ones with the most (and rarest) words first.
    terms = " or ".join(re.findall(r"\w+", question))
    rows = conn.execute(
        HYBRID_SQL,
        {"terms": terms, "vector": str(query_vector), "candidates": CANDIDATES, "k": K, "limit": limit},
    ).fetchall()
    return [Chunk(*row) for row in rows]
