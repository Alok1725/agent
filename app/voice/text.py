"""Turn the agent's written answer into text a voice can read aloud."""

MAX_SPEECH_CHARS = 200  # Orpheus reads at most 200 characters per request


def for_speech(text: str) -> str:
    return text


def split_for_speech(text: str, limit: int = MAX_SPEECH_CHARS) -> list[str]:
    return [text]
