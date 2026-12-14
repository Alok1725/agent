"""Save chunks in Postgres and find the ones closest in meaning to a question."""

import psycopg

from app.rag.chunking import Chunk


def create_schema(conn: psycopg.Connection, dimensions: int) -> None:
    pass


def save_chunks(conn: psycopg.Connection, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    pass


def search(conn: psycopg.Connection, query_vector: list[float], limit: int = 4) -> list[Chunk]:
    return []
