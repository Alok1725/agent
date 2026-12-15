import pytest

from app.rag.chunking import Chunk
from app.rag.store import create_schema, hybrid_search, replace_chunks, search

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


TURNSTILE = Chunk("Office Guide", "Entrances", "Use the turnstile on the left with your badge.")


def test_a_keyword_match_can_outrank_the_closest_vector(db):
    create_schema(db, dimensions=3)
    replace_chunks(db, [LEAVE, VPN, TURNSTILE], [[1, 0, 0], [0, 1, 0], [0, 0, 1]])

    # By meaning alone the order would be LEAVE, VPN, TURNSTILE, but only
    # TURNSTILE contains the word being asked about.
    assert hybrid_search(db, "Where is the turnstile?", [0.6, 0.3, 0.1], limit=1) == [TURNSTILE]


def _stored(db):
    create_schema(db, dimensions=3)
    replace_chunks(db, [LEAVE, VPN, TURNSTILE], [[1, 0, 0], [0, 1, 0], [0, 0, 1]])


def test_meaning_alone_still_works_when_no_words_match(db):
    _stored(db)

    assert hybrid_search(db, "What about the weekend?", [0.1, 0.9, 0], limit=1) == [VPN]


@pytest.mark.parametrize(
    "question",
    ["", "?!", "how do I?", "the", "can I work from home or abroad?", "or", "OR or Or", "it's \"quoted\" -dash & (brackets) ; DROP TABLE x; --", "a:b | c <-> d"],
)
def test_awkward_questions_do_not_break_search(db, question):
    _stored(db)

    assert hybrid_search(db, question, [0.9, 0.1, 0], limit=1) == [LEAVE]
