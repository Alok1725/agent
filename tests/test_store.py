from app.rag.chunking import Chunk
from app.rag.store import create_schema, replace_chunks, search

LEAVE = Chunk("Leave Policy", "Annual leave", "24 days a year.")
VPN = Chunk("IT Security Policy", "VPN", "Use the VPN outside the office.")


def test_search_returns_the_closest_chunks_first(db):
    create_schema(db, dimensions=3)
    replace_chunks(db, [LEAVE, VPN], [[1, 0, 0], [0, 1, 0]])

    assert search(db, [0.1, 0.9, 0], limit=2) == [VPN, LEAVE]
    assert search(db, [0.9, 0.1, 0], limit=1) == [LEAVE]


def test_saving_again_replaces_the_old_chunks(db):
    create_schema(db, dimensions=3)
    replace_chunks(db, [LEAVE, VPN], [[1, 0, 0], [0, 1, 0]])
    replace_chunks(db, [VPN], [[0, 1, 0]])

    assert search(db, [1, 0, 0], limit=10) == [VPN]
