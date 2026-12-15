"""The search tool the agent can call."""

from collections.abc import Callable

from langchain_core.tools import StructuredTool

from app.rag.chunking import Chunk


def format_passages(chunks: list[Chunk]) -> str:
    """What the model reads: each passage labelled with where it came from."""
    if not chunks:
        return "No matching policy passages were found."
    return "\n\n".join(
        f"Source: {chunk.document} > {chunk.section}\n{chunk.text}" for chunk in chunks
    )


def make_search_tool(search: Callable[[str], list[Chunk]]) -> StructuredTool:
    """Wrap a search function as a tool. The model sees only the name and description."""

    def search_policies(question: str) -> str:
        return format_passages(search(question))

    return StructuredTool.from_function(
        search_policies,
        name="search_policies",
        description=(
            "Search the company's HR and IT policy documents. Use it for any question "
            "about leave, remote work, expenses, IT security or IT support. "
            "Input is the employee's question in plain words."
        ),
    )
