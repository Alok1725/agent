"""Signed session tokens: who is logged in, and which conversation is theirs.

The token is readable but cannot be changed: it carries a signature made with a secret
only the server knows (itsdangerous, the library Flask uses). Edit "E102" to "E101" and
the signature no longer matches. The server keeps no session list, so any copy of the
server with the same secret can check any token.
"""

import secrets
from dataclasses import dataclass

from itsdangerous import BadData, URLSafeTimedSerializer


class InvalidSession(Exception):
    """Missing, edited, signed with another secret, or too old."""


@dataclass(frozen=True)
class Session:
    employee_id: str
    thread_id: str


class SessionSigner:
    def __init__(self, secret: str, max_age_seconds: int = 8 * 3600):
        # The salt keeps these tokens from being valid for any other use of the secret.
        self._serializer = URLSafeTimedSerializer(secret, salt="helpdesk-session")
        self.max_age_seconds = max_age_seconds

    def issue(self, employee_id: str) -> str:
        # A fresh random conversation id per login; nobody can guess someone else's.
        return self._serializer.dumps({"employee_id": employee_id, "thread_id": secrets.token_urlsafe(16)})

    def read(self, token: str) -> Session:
        try:
            data = self._serializer.loads(token, max_age=self.max_age_seconds)
            return Session(data["employee_id"], data["thread_id"])
        except (BadData, KeyError, TypeError) as error:
            raise InvalidSession("Please log in again.") from error
