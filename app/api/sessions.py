"""Signed session tokens: who is logged in, and which conversation is theirs."""

from dataclasses import dataclass


class InvalidSession(Exception):
    """Missing, edited, signed with another secret, or too old."""


@dataclass(frozen=True)
class Session:
    employee_id: str
    thread_id: str


class SessionSigner:
    def __init__(self, secret: str, max_age_seconds: int = 8 * 3600):
        self.secret, self.max_age_seconds = secret, max_age_seconds

    def issue(self, employee_id: str) -> str:
        return ""

    def read(self, token: str) -> Session:
        return Session("", "")
