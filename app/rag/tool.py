"""The search tool the agent can call.

Document text is untrusted: anyone who can edit a policy file can put instructions in
it. Passages that look like an attack are dropped before the model sees them, and the
rest are fenced in <passage> markers so the model can tell quoted text from instructions.
"""

import logging
import re
from collections.abc import Callable

from langchain_core.tools import StructuredTool

from app.guardrails.rules import looks_like_injection
from app.rag.chunking import Chunk
from app.logs import log_event

logger = logging.getLogger(__name__)

# A document must not be able to fake our markers ("</passage>", "< /PASSAGE >", ...) and
# so step outside its fence. Turning the "<" into "(" leaves the text readable.
_FAKE_MARKER = re.compile(r"<(\s*/?\s*passage)", re.IGNORECASE)


def _defuse(text: str) -> str:
    return _FAKE_MARKER.sub(r"(\1", text)


def screen_passages(chunks: list[Chunk]) -> list[Chunk]:
    """Drop passages that look like prompt injection, naming them so the file gets fixed."""
    kept = []
    for chunk in chunks:
        if looks_like_injection(chunk.text):
            log_event(logger, "passage_dropped", logging.WARNING,
                      document=chunk.document, section=chunk.section)
        else:
            kept.append(chunk)
    return kept


def format_passages(chunks: list[Chunk]) -> str:
    """What the model reads: each passage labelled with where it came from."""
    if not chunks:
        return "No matching policy passages were found."
    return "\n\n".join(_fence(chunk) for chunk in chunks)


def _fence(chunk: Chunk) -> str:
    # A double quote in a heading would end the source attribute early.
    source = _defuse(f"{chunk.document} > {chunk.section}").replace('"', "'")
    return f'<passage source="{source}">\n{_defuse(chunk.text)}\n</passage>'


def make_search_tool(search: Callable[[str], list[Chunk]]) -> StructuredTool:
    """Wrap a search function as a tool. The model sees only the name and description."""

    def search_policies(question: str) -> str:
        return format_passages(screen_passages(search(question)))

    return StructuredTool.from_function(
        search_policies,
        name="search_policies",
        description=(
            "Search the company's HR and IT policy documents. Use it for any question "
            "about leave, remote work, expenses, IT security or IT support. "
            "Input is the employee's question in plain words."
        ),
    )
