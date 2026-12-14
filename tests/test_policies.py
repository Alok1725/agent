"""Checks on the real policy documents the agent answers from."""

from pathlib import Path

from app.rag.chunking import MAX_CHARS, load_chunks

POLICIES = Path(__file__).parent.parent / "data" / "policies"


def test_policy_documents_cover_hr_and_it_and_can_be_cited():
    chunks = load_chunks(POLICIES)

    assert {chunk.document for chunk in chunks} == {
        "Leave Policy",
        "Remote Work Policy",
        "Expense Policy",
        "IT Security Policy",
        "IT Support Guide",
    }
    assert all(len(chunk.text) <= MAX_CHARS for chunk in chunks)
    # A citation names a document and section, so that pair must be unambiguous.
    citations = [(chunk.document, chunk.section) for chunk in chunks]
    assert len(citations) == len(set(citations))
