"""Turn text into embeddings with a small model that runs on this machine."""

from app.rag.chunking import Chunk


def embedding_text(chunk: Chunk) -> str:
    return chunk.text
