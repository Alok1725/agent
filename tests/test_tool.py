from app.rag.chunking import Chunk
from app.rag.tool import format_passages


def test_each_passage_names_its_document_and_section():
    chunks = [
        Chunk("Leave Policy", "Sick leave", "12 days a year."),
        Chunk("IT Security Policy", "VPN", "Use the VPN outside the office."),
    ]

    assert format_passages(chunks) == (
        "Source: Leave Policy > Sick leave\n12 days a year.\n\n"
        "Source: IT Security Policy > VPN\nUse the VPN outside the office."
    )


def test_says_so_when_nothing_was_found():
    assert format_passages([]) == "No matching policy passages were found."
