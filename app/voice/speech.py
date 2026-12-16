"""Speech-to-text (Whisper) and text-to-speech (Orpheus), both hosted by Groq.

The Groq client is passed in, so tests can hand over a fake one.
"""

import io
import wave

from app.voice.text import for_speech, split_for_speech

# Push-to-talk questions are short; Groq itself accepts up to 25 MB.
MAX_AUDIO_BYTES = 5_000_000


class VoiceError(Exception):
    """Something the user can fix, such as an empty recording. Safe to show."""


class Transcriber:
    def __init__(self, client, model: str = "whisper-large-v3-turbo"):
        self.client, self.model = client, model

    def __call__(self, audio: bytes, filename: str = "question.webm") -> str:
        # Checked before sending, so a bad recording costs no request from the daily quota.
        if not audio:
            raise VoiceError("No audio was received. Hold the button while you speak.")
        if len(audio) > MAX_AUDIO_BYTES:
            raise VoiceError("That recording is too long. Please ask a shorter question.")
        result = self.client.audio.transcriptions.create(
            file=(filename, audio), model=self.model, language="en"
        )
        text = result.text.strip()
        if not text:
            raise VoiceError("I could not hear any words. Please try again.")
        return text


class Speaker:
    def __init__(self, client, model: str = "canopylabs/orpheus-v1-english", voice: str = "troy"):
        self.client, self.model, self.voice = client, model, voice

    def __call__(self, text: str) -> bytes:
        pieces = split_for_speech(for_speech(text))
        if not pieces:
            return b""
        wavs = [
            self.client.audio.speech.create(
                model=self.model, voice=self.voice, input=piece, response_format="wav"
            ).read()
            for piece in pieces
        ]
        return join_wavs(wavs)


def join_wavs(wavs: list[bytes]) -> bytes:
    """One WAV file from several, played one after another."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        params = None
        for data in wavs:
            with wave.open(io.BytesIO(data)) as piece:
                shape = (piece.getnchannels(), piece.getsampwidth(), piece.getframerate())
                if params is None:
                    params = shape
                    out.setnchannels(shape[0])
                    out.setsampwidth(shape[1])
                    out.setframerate(shape[2])
                elif shape != params:
                    raise ValueError(f"WAV pieces differ: {shape} vs {params}")
                out.writeframes(piece.readframes(piece.getnframes()))
    return buffer.getvalue()
