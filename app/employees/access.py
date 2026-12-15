"""Who may see whose records. The rules live here, in plain code, not in a prompt."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Identity:
    """The logged-in user. It comes from the login, never from the model."""

    employee_id: str
    role: Literal["employee", "hr"]


class AccessDenied(Exception):
    """The asker is not allowed to see that record."""


class InvalidEmployeeId(ValueError):
    """The text is not an employee id such as E102."""


def resolve_target(who: Identity, employee_id: str | None = None) -> str:
    if employee_id is None or employee_id == who.employee_id:
        return who.employee_id
    if who.role == "hr":
        return employee_id
    raise AccessDenied(f"{who.employee_id} may not see {employee_id}")
