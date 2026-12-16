"""Turn the agent's written answer into text a voice can read aloud."""

import re

MAX_SPEECH_CHARS = 200  # Orpheus reads at most 200 characters per request
MAX_SPOKEN_CHARS = 600
ON_SCREEN = "The full answer is on screen."

_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")  # [text](url) -> text
_BRACKETS = re.compile(r"\[[^\]]*\]")  # Orpheus treats [whisper] etc. as voice directions
_PII_LABEL = re.compile(r"<[A-Z_]+>")  # left by the PII guard, e.g. <EMAIL_ADDRESS>
_LINE_START = re.compile(r"^\s*(?:#+|[*-]|\d+\.)\s+")  # headings, bullets, numbered items
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def for_speech(text: str) -> str:
    text = _LINK.sub(r"\1", text)
    text = _BRACKETS.sub("", text)
    text = _PII_LABEL.sub("hidden", text)
    text = text.replace(" > ", ", ")  # citations: "Leave Policy, Sick leave"
    text = re.sub(r"\*\*|__|`", "", text)
    lines = []
    for line in text.splitlines():
        line = " ".join(_LINE_START.sub("", line).split())
        if not line:
            continue
        # A heading or bullet has no full stop; add one so the voice pauses.
        lines.append(line + "." if line[-1].isalnum() else line)
    return " ".join(lines)


def split_for_speech(text: str, limit: int = MAX_SPEECH_CHARS) -> list[str]:
    """Pieces of at most `limit` characters, cut at sentence ends where possible."""
    pieces: list[str] = []
    for sentence in _SENTENCE_END.split(text.strip()):
        # A sentence that is too long on its own is cut between words.
        for part in _fit(sentence, limit) if len(sentence) > limit else [sentence]:
            if pieces and len(pieces[-1]) + 1 + len(part) <= limit:
                pieces[-1] += " " + part
            elif part:
                pieces.append(part)
    return pieces


def _fit(sentence: str, limit: int) -> list[str]:
    parts: list[str] = []
    for word in sentence.split():
        if parts and len(parts[-1]) + 1 + len(word) <= limit:
            parts[-1] += " " + word
        else:
            # A single word longer than the limit (a long link) is cut into pieces.
            parts.extend(word[i : i + limit] for i in range(0, len(word), limit))
    return parts
