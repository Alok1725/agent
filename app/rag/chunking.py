"""Split policy documents into small pieces that can be searched and cited."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    document: str
    section: str
    text: str


def chunk_markdown(markdown: str) -> list[Chunk]:
    return []
