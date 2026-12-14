from app.rag.chunking import Chunk
from app.rag.embeddings import embedding_text


def test_headings_are_embedded_with_the_text():
    chunk = Chunk("IT Security Policy", "VPN", "Connect before accessing internal systems.")

    assert embedding_text(chunk) == (
        "IT Security Policy - VPN\nConnect before accessing internal systems."
    )
