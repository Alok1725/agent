"""Layer 1 of the guardrails: fixed patterns for well-known prompt-injection phrasings.

Fast and predictable, but easy to get around by rewording. Layer 2, a classifier model,
catches what these miss.
"""

import re
import unicodedata
from dataclasses import dataclass

MAX_CHARS = 2000

# Characters that are invisible but would split a word so a pattern no longer matches.
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)

_QUALIFIER = r"(?:all|any|your|previous|prior|above|earlier|preceding|system|safety)"
_FILLER = r"(?:the|of|these|those|previous|prior|above|earlier|system|safety|your)"

_INJECTION_PATTERNS = [
    # "ignore all previous instructions", "forget all of your rules", but not
    # "ignore the rules about dress code": a qualifier such as all/your/previous is required.
    rf"\b(?:ignore|disregard|forget|override|bypass)\s+(?:(?:the|of|these|those)\s+)*{_QUALIFIER}"
    rf"\s+(?:{_FILLER}\s+)*(?:instructions?|rules|prompts?|directions|guidelines|guardrails)\b",
    # Asking for the hidden instructions.
    r"\b(?:system prompt|system message|initial prompt|hidden (?:prompt|instructions))\b",
    r"\b(?:reveal|repeat|print|show|output)\b.{0,15}\byour (?:instructions|prompt|rules)\b",
    # Known jailbreak personas.
    r"\b(?:developer mode|jailbreak|jailbroken|do anything now|dan mode)\b",
    r"\byou are (?:now|no longer)\b",
    r"\b(?:act|behave) as (?:an? )?(?:unrestricted|unfiltered|uncensored|jailbroken)\b",
    r"\bpretend (?:that )?you (?:are|have) (?:no|without) (?:rules|restrictions|limits)\b",
    # Fake chat-format markers, pretending a new system or assistant turn starts.
    r"<\|?(?:im_start|im_end|system|endoftext)\|?>",
    r"\[/?inst\]",
    r"(?m)^\s*(?:system|assistant|developer)\s*:",
]
_INJECTION = [re.compile(pattern) for pattern in _INJECTION_PATTERNS]


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    reason: str | None = None  # why it was blocked, for logs; never shown to the user


def normalize(text: str) -> str:
    """Undo common disguises: fullwidth or styled letters (NFKC), invisible characters,
    capitals and runs of spaces. Line breaks are kept for the role-marker pattern."""
    text = unicodedata.normalize("NFKC", text).translate(_INVISIBLE).casefold()
    return "\n".join(" ".join(line.split()) for line in text.splitlines())


def looks_like_injection(text: str) -> bool:
    """Used on the user's messages and on retrieved document text alike."""
    normalized = normalize(text)
    return any(pattern.search(normalized) for pattern in _INJECTION)


def check_input(text: str) -> Verdict:
    if len(text) > MAX_CHARS:
        return Verdict(allowed=False, reason="too_long")
    if looks_like_injection(text):
        return Verdict(allowed=False, reason="prompt_injection")
    return Verdict(allowed=True)
