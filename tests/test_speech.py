import io
import wave
from types import SimpleNamespace

import pytest

from app.voice.speech import MAX_AUDIO_BYTES, Speaker, Transcriber, VoiceError, join_wavs
from app.voice.text import MAX_SPEECH_CHARS


def make_wav(frames: int, rate: int = 24000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\x01\x00" * frames)
    return buffer.getvalue()


def frame_count(wav: bytes) -> int:
    with wave.open(io.BytesIO(wav)) as audio:
        return audio.getnframes()


class FakeGroq:
    """Records requests like the Groq client would receive them."""

    def __init__(self, transcript=" How many sick days do I get? "):
        self.transcribed, self.spoken = [], []
        create_transcript = lambda **kw: self.transcribed.append(kw) or SimpleNamespace(text=transcript)  # noqa: E731
        create_speech = lambda **kw: self.spoken.append(kw) or SimpleNamespace(read=lambda: make_wav(100))  # noqa: E731
        self.audio = SimpleNamespace(
            transcriptions=SimpleNamespace(create=create_transcript),
            speech=SimpleNamespace(create=create_speech),
        )


def test_a_recording_becomes_the_question_text():
    groq = FakeGroq()

    text = Transcriber(groq, model="whisper-x")(b"audio", filename="q.webm")

    assert text == "How many sick days do I get?"
    assert groq.transcribed == [{"file": ("q.webm", b"audio"), "model": "whisper-x", "language": "en"}]


@pytest.mark.parametrize("audio", [b"", b"x" * (MAX_AUDIO_BYTES + 1)])
def test_empty_or_oversized_recordings_are_refused_before_any_request(audio):
    groq = FakeGroq()

    with pytest.raises(VoiceError):
        Transcriber(groq)(audio)
    assert groq.transcribed == []


def test_a_recording_with_no_words_is_reported_not_answered():
    with pytest.raises(VoiceError):
        Transcriber(FakeGroq(transcript="  "))(b"audio")


def test_a_long_answer_is_read_in_pieces_and_returned_as_one_wav():
    groq = FakeGroq()
    answer = "**Sick leave:** employees receive twelve days of paid sick leave per year. " * 6

    wav = Speaker(groq, model="orpheus-x", voice="troy")(answer)

    assert len(groq.spoken) > 1
    assert all(len(request["input"]) <= MAX_SPEECH_CHARS for request in groq.spoken)
    assert all("**" not in request["input"] for request in groq.spoken)  # made speakable first
    assert {(r["model"], r["voice"], r["response_format"]) for r in groq.spoken} == {("orpheus-x", "troy", "wav")}
    assert frame_count(wav) == 100 * len(groq.spoken)


def test_nothing_to_say_makes_no_request():
    groq = FakeGroq()

    assert Speaker(groq)("  ") == b""
    assert groq.spoken == []


def test_wav_pieces_are_joined_end_to_end():
    assert frame_count(join_wavs([make_wav(10), make_wav(25)])) == 35


def test_pieces_in_different_formats_are_not_glued_together():
    with pytest.raises(ValueError):
        join_wavs([make_wav(10, rate=24000), make_wav(10, rate=16000)])
