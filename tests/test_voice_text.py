import pytest

from app.voice.text import MAX_SPEECH_CHARS, MAX_SPOKEN_CHARS, ON_SCREEN, for_speech, split_for_speech


@pytest.mark.parametrize(
    "written, spoken",
    [
        # Markdown marks would be read out or ignored unpredictably.
        ("You get **12 days**.", "You get 12 days."),
        ("Balances:\n\n* **Annual:** 15 left\n* Sick: 10 left", "Balances: Annual: 15 left. Sick: 10 left."),
        ("## Leave\nTake it early.", "Leave. Take it early."),
        # Citations stay on screen but are not read out: they double the length.
        ("12 days. (Leave Policy > Sick leave)", "12 days."),
        ("15 days left (Employee record).", "15 days left."),
        ("Use the VPN.\n\n**Sources:** (IT Security Policy > VPN), (IT Support Guide > VPN)", "Use the VPN."),
        # Labels left by the PII guard are said as "hidden".
        ("Her email is <EMAIL_ADDRESS>.", "Her email is hidden."),
        # Square brackets are voice directions for Orpheus, such as [whisper]: drop them.
        ("See [the portal](https://it.lumora.example). [whisper] Done.", "See the portal. Done."),
    ],
)
def test_answers_are_rewritten_for_reading_aloud(written, spoken):
    assert for_speech(written) == spoken


def test_short_text_is_one_piece():
    assert split_for_speech("You get 12 days.") == ["You get 12 days."]


def test_long_text_is_split_at_sentence_ends_within_the_limit():
    sentence = "Employees receive twelve days of paid sick leave per calendar year. "
    text = (sentence * 5).strip()

    pieces = split_for_speech(text)

    assert all(len(piece) <= MAX_SPEECH_CHARS for piece in pieces)
    assert all(piece.endswith(".") for piece in pieces)
    assert " ".join(pieces) == text


def test_a_sentence_longer_than_the_limit_is_split_between_words():
    text = " ".join(["word"] * 100)  # 499 characters, no full stop

    pieces = split_for_speech(text, limit=50)

    assert all(0 < len(piece) <= 50 for piece in pieces)
    assert " ".join(pieces) == text


def test_nothing_to_say_gives_no_pieces():
    assert split_for_speech("   ") == []


def test_a_long_answer_is_cut_at_a_sentence_end_and_points_to_the_screen():
    sentence = "Employees receive twelve days of paid sick leave per calendar year."
    spoken = for_speech(" ".join([sentence] * 20))

    assert len(spoken) <= MAX_SPOKEN_CHARS
    assert spoken.endswith(sentence + " " + ON_SCREEN)


def test_a_short_answer_is_not_cut():
    assert ON_SCREEN not in for_speech("You get 12 days.")
