"""Turn the agent's written answer into text a voice can read aloud."""

import re

MAX_SPEECH_CHARS = 200  # Orpheus reads at most 200 characters per request
# Orpheus allows 100 requests a day on the free tier, one per 200 characters. Speaking
# at most 600 characters (3 requests) keeps answers short to listen to and saves quota;
# the full text, with citations, is always shown on screen.
MAX_SPOKEN_CHARS = 600
ON_SCREEN = "The full answer is on screen."

_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")  # [text](url) -> text
_BRACKETS = re.compile(r"\[[^\]]*\]")  # Orpheus treats [whisper] etc. as voice directions
# "(Leave Policy > Sick leave)" or "(Employee record)": shown on screen, not read out.
_CITATION = re.compile(r"\s*\((?:[^()]*\s>\s[^()]*|Employee record)\)")
_PII_LABEL = re.compile(r"<[A-Z_]+>")  # left by the PII guard, e.g. <EMAIL_ADDRESS>
_LINE_START = re.compile(r"^\s*(?:#+|[*-]|\d+\.)\s+")  # headings, bullets, numbered items
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def for_speech(text: str) -> str:
    text = _LINK.sub(r"\1", text)
    text = _BRACKETS.sub("", text)
    text = _CITATION.sub("", text)
    text = _PII_LABEL.sub("hidden", text)
    text = text.replace(" > ", ", ")
    text = re.sub(r"\*\*|__|`", "", text)
    lines = []
    for line in text.splitlines():
        line = " ".join(_LINE_START.sub("", line).split())
        if not line or line.lower().startswith("sources:"):
            continue
        # A heading or bullet has no full stop; add one so the voice pauses.
        lines.append(line + "." if line[-1].isalnum() else line)
    spoken = " ".join(lines)
    if len(spoken) <= MAX_SPOKEN_CHARS:
        return spoken
    # Keep whole sentences that fit, leaving room for the pointer to the screen.
    first_part = split_for_speech(spoken, limit=MAX_SPOKEN_CHARS - len(ON_SCREEN) - 1)[0]
    return f"{first_part} {ON_SCREEN}"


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
