"""Who may see whose records. The rules live here, in plain code, not in a prompt."""

import re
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


EMPLOYEE_ID = re.compile(r"E[0-9]{3}")  # [0-9], not \d, which also matches other scripts' digits


def resolve_target(who: Identity, employee_id: str | None = None) -> str:
    """Return the employee whose record the asker wants, or raise if not allowed.

    No id means the asker's own record. Only HR may name someone else.
    """
    if employee_id is None:
        return who.employee_id

    employee_id = employee_id.strip().upper()
    if not EMPLOYEE_ID.fullmatch(employee_id):
        raise InvalidEmployeeId(f"Not an employee id: {employee_id!r}")

    if employee_id == who.employee_id or who.role == "hr":
        return employee_id
    raise AccessDenied(f"{who.employee_id} may not see {employee_id}")
