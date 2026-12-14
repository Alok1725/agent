"""Split policy documents into small pieces that can be searched and cited."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    document: str
    section: str
    text: str


def chunk_markdown(markdown: str) -> list[Chunk]:
    """One chunk per '## ' section; the '# ' line is the document title.

    Text before the first section becomes an 'Introduction' chunk.
    """
    preamble, *sections = markdown.split("\n## ")
    title_line, _, introduction = preamble.partition("\n")
    title = title_line.removeprefix("# ").strip()

    parts = [("Introduction", introduction)]
    for section in sections:
        heading, _, body = section.partition("\n")
        parts.append((heading.strip(), body))

    return [Chunk(title, heading, body.strip()) for heading, body in parts if body.strip()]
