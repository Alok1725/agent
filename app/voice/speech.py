"""Speech-to-text (Whisper) and text-to-speech (Orpheus), both hosted by Groq."""


# Push-to-talk questions are short; Groq itself accepts up to 25 MB.
MAX_AUDIO_BYTES = 5_000_000


class VoiceError(Exception):
    """Something the user can fix, such as an empty recording. Safe to show."""


class Transcriber:
    def __init__(self, client, model: str = "whisper-large-v3-turbo"):
        self.client, self.model = client, model

    def __call__(self, audio: bytes, filename: str = "question.webm") -> str:
        return ""


class Speaker:
    def __init__(self, client, model: str = "canopylabs/orpheus-v1-english", voice: str = "troy"):
        self.client, self.model, self.voice = client, model, voice

    def __call__(self, text: str) -> bytes:
        return b""


def join_wavs(wavs: list[bytes]) -> bytes:
    return b""
