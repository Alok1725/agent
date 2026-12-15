"""Who may see whose records. The rules live here, in plain code, not in a prompt."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Identity:
    """The logged-in user. It comes from the login, never from the model."""

    employee_id: str
    role: Literal["employee", "hr"]


def resolve_target(who: Identity, employee_id: str | None = None) -> str:
    return who.employee_id
