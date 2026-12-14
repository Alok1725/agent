"""Split policy documents into small pieces that can be searched and cited."""

from dataclasses import dataclass
from pathlib import Path

# Embedding models only read a limited amount of text, so chunks are kept small.
MAX_CHARS = 1000


@dataclass(frozen=True)
class Chunk:
    document: str
    section: str
    text: str


def chunk_markdown(markdown: str) -> list[Chunk]:
    """One chunk per '## ' section; the '# ' line is the document title.

    Text before the first section becomes an 'Introduction' chunk.
    A section longer than MAX_CHARS becomes several chunks.
    """
    preamble, *sections = markdown.split("\n## ")
    title_line, _, introduction = preamble.partition("\n")
    title = title_line.removeprefix("# ").strip()

    parts = [("Introduction", introduction)]
    for section in sections:
        heading, _, body = section.partition("\n")
        parts.append((heading.strip(), body))

    return [
        Chunk(title, heading, piece)
        for heading, body in parts
        for piece in _split_by_size(body.strip())
    ]


def _split_by_size(text: str) -> list[str]:
    """Pack whole paragraphs into pieces of up to MAX_CHARS.

    A single paragraph longer than the limit is kept whole, not cut mid-sentence.
    """
    pieces: list[str] = []
    for paragraph in filter(None, text.split("\n\n")):
        if pieces and len(pieces[-1]) + len(paragraph) + 2 <= MAX_CHARS:
            pieces[-1] += "\n\n" + paragraph
        else:
            pieces.append(paragraph)
    return pieces


def load_chunks(directory: Path) -> list[Chunk]:
    """Chunk every .md file in a folder, in filename order."""
    return [
        chunk
        for path in sorted(directory.glob("*.md"))
        for chunk in chunk_markdown(path.read_text(encoding="utf-8"))
    ]
