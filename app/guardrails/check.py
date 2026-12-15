"""The input check every message goes through, typed or spoken."""

from collections.abc import Callable

from app.guardrails.rules import Verdict, check_input


def make_input_check(classify: Callable[[str], Verdict]) -> Callable[[str], Verdict]:
    return check_input
