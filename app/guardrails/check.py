"""The input check every message goes through, typed or spoken."""

from collections.abc import Callable

from app.guardrails.rules import Verdict, check_input


def make_input_check(classify: Callable[[str], Verdict]) -> Callable[[str], Verdict]:
    """Patterns first, because they are free and instant; the classifier model only
    sees what they let through."""

    def check(text: str) -> Verdict:
        verdict = check_input(text)
        return verdict if not verdict.allowed else classify(text)

    return check
