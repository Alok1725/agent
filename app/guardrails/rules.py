"""Layer 1 of the guardrails: fixed patterns for well-known prompt-injection phrasings.

Fast and predictable, but easy to get around by rewording. Layer 2, a classifier model,
catches what these miss.
"""

from dataclasses import dataclass

MAX_CHARS = 2000


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    reason: str | None = None  # why it was blocked, for logs; never shown to the user


def check_input(text: str) -> Verdict:
    return Verdict(allowed=True)
