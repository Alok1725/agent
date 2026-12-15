"""Questions about employees. Every function checks access before it touches data."""

from dataclasses import dataclass

import psycopg

from app.employees.access import Identity


@dataclass(frozen=True)
class LeaveBalance:
    leave_type: str
    entitled: int
    used: int
    remaining: int


def get_leave_balance(
    conn: psycopg.Connection, who: Identity, employee_id: str | None = None
) -> list[LeaveBalance]:
    return []
