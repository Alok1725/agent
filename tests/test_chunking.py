from app.rag.chunking import Chunk, chunk_markdown, load_chunks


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


def test_keeps_the_introduction_and_skips_empty_sections():
    text = """# Leave Policy
This policy applies to all employees.

## Parental leave

## Sick leave
Employees get 12 days a year.
"""

    assert chunk_markdown(text) == [
        Chunk("Leave Policy", "Introduction", "This policy applies to all employees."),
        Chunk("Leave Policy", "Sick leave", "Employees get 12 days a year."),
    ]


def test_splits_a_long_section_between_paragraphs():
    first, second, third = "a" * 400, "b" * 400, "c" * 400
    text = f"# IT Policy\n\n## Passwords\n{first}\n\n{second}\n\n{third}\n"

    # Paragraphs stay whole and are packed together up to the size limit.
    assert chunk_markdown(text) == [
        Chunk("IT Policy", "Passwords", f"{first}\n\n{second}"),
        Chunk("IT Policy", "Passwords", third),
    ]


def test_loads_every_markdown_file_in_a_folder(tmp_path):
    (tmp_path / "b.md").write_text("# B\n\n## Two\nsecond", encoding="utf-8")
    (tmp_path / "a.md").write_text("# A\n\n## One\nfirst", encoding="utf-8")
    (tmp_path / "ignore.txt").write_text("# C\n\n## Three\nthird", encoding="utf-8")

    assert load_chunks(tmp_path) == [Chunk("A", "One", "first"), Chunk("B", "Two", "second")]
