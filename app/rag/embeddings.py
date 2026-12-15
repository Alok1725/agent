"""Turn text into embeddings with a small model that runs on this machine."""

from functools import cached_property
from pathlib import Path

from fastembed import TextEmbedding

from app.rag.chunking import Chunk

MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSIONS = 384  # length of this model's vectors
# Outside the project, so the model files are not synced or committed.
CACHE_DIR = Path.home() / ".cache" / "fastembed"


def embedding_text(chunk: Chunk) -> str:
    """Include the headings: a section may never repeat its own topic in the body."""
    return f"{chunk.document} - {chunk.section}\n{chunk.text}"


class Embedder:
    @cached_property
    def _model(self) -> TextEmbedding:
        # Loaded on first use; the first ever run downloads the model.
        return TextEmbedding(MODEL_NAME, cache_dir=str(CACHE_DIR))

    def embed_chunks(self, chunks: list[Chunk]) -> list[list[float]]:
        texts = [embedding_text(chunk) for chunk in chunks]
        return [vector.tolist() for vector in self._model.passage_embed(texts)]

    def embed_question(self, question: str) -> list[float]:
        return next(iter(self._model.query_embed(question))).tolist()
