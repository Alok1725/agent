import time

import pytest

from app.api.sessions import InvalidSession, SessionSigner


def test_a_token_says_who_is_logged_in_and_which_conversation_is_theirs():
    signer = SessionSigner("secret")

    session = signer.read(signer.issue("E102"))

    assert session.employee_id == "E102"
    assert len(session.thread_id) >= 16  # random, so nobody can guess another's thread


def test_each_login_starts_a_new_conversation():
    signer = SessionSigner("secret")

    first, second = signer.read(signer.issue("E102")), signer.read(signer.issue("E102"))

    assert first.thread_id != second.thread_id


def test_an_edited_token_is_refused():
    signer = SessionSigner("secret")
    token = signer.issue("E102")
    payload, rest = token.split(".", 1)
    # Swap one character of the readable part, as someone trying "E101" would.
    edited = payload[:-1] + ("A" if payload[-1] != "A" else "B") + "." + rest

    with pytest.raises(InvalidSession):
        signer.read(edited)


@pytest.mark.parametrize("token", ["", "not-a-token", "a.b.c"])
def test_garbage_is_refused(token):
    with pytest.raises(InvalidSession):
        SessionSigner("secret").read(token)


def test_a_token_signed_with_another_secret_is_refused():
    token = SessionSigner("someone else's secret").issue("E101")

    with pytest.raises(InvalidSession):
        SessionSigner("secret").read(token)


def test_an_old_token_expires(monkeypatch):
    signer = SessionSigner("secret", max_age_seconds=60)
    token = signer.issue("E102")
    later = time.time() + 61
    monkeypatch.setattr(time, "time", lambda: later)

    with pytest.raises(InvalidSession):
        signer.read(token)
