from app.rag.chunking import Chunk, chunk_markdown


def test_splits_a_document_at_its_section_headings():
    text = """# Leave Policy

## Annual leave
Employees get 24 days a year.

## Sick leave
Employees get 12 days a year.
"""

    assert chunk_markdown(text) == [
        Chunk("Leave Policy", "Annual leave", "Employees get 24 days a year."),
        Chunk("Leave Policy", "Sick leave", "Employees get 12 days a year."),
    ]
