"""The input check every message goes through, typed or spoken."""

import logging
from collections.abc import Callable

from app.guardrails.rules import Verdict, check_input
from app.logs import log_event

logger = logging.getLogger(__name__)


def make_input_check(classify: Callable[[str], Verdict]) -> Callable[[str], Verdict]:
    """Patterns first, because they are free and instant; the classifier model only
    sees what they let through."""

    def check(text: str) -> Verdict:
        verdict, layer = check_input(text), "patterns"
        if verdict.allowed:
            verdict, layer = classify(text), "classifier"
        if not verdict.allowed:
            # The reason, never the text: blocked messages are often the most sensitive.
            log_event(logger, "input_blocked", layer=layer, reason=verdict.reason)
        return verdict

    return check
