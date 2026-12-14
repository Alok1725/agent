"""Split policy documents into small pieces that can be searched and cited."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    document: str
    section: str
    text: str


def chunk_markdown(markdown: str) -> list[Chunk]:
    """One chunk per '## ' section; the '# ' line is the document title."""
    title, *sections = markdown.split("\n## ")
    title = title.removeprefix("# ").strip()

    chunks = []
    for section in sections:
        heading, _, body = section.partition("\n")
        chunks.append(Chunk(title, heading.strip(), body.strip()))
    return chunks
