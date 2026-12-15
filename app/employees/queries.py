"""Questions about employees. Every function checks access before it touches data."""

from dataclasses import dataclass
from datetime import date

import psycopg

from app.employees.access import Identity, resolve_target


@dataclass(frozen=True)
class LeaveBalance:
    leave_type: str
    entitled: int
    used: int
    remaining: int


def get_leave_balance(
    conn: psycopg.Connection, who: Identity, employee_id: str | None = None
) -> list[LeaveBalance]:
    target = resolve_target(who, employee_id)  # raises if not allowed, before any query
    rows = conn.execute(
        """
        SELECT leave_type, entitled, used, entitled - used
        FROM leave_balances WHERE employee_id = %s ORDER BY leave_type
        """,
        (target,),
    ).fetchall()
    return [LeaveBalance(*row) for row in rows]


@dataclass(frozen=True)
class Profile:
    employee_id: str
    name: str
    email: str
    department: str


def get_profile(
    conn: psycopg.Connection, who: Identity, employee_id: str | None = None
) -> Profile | None:
    target = resolve_target(who, employee_id)
    row = conn.execute(
        "SELECT id, name, email, department FROM employees WHERE id = %s", (target,)
    ).fetchone()
    return Profile(*row) if row else None


@dataclass(frozen=True)
class Asset:
    asset_tag: str
    kind: str
    model: str
    assigned_on: date


def get_assets(
    conn: psycopg.Connection, who: Identity, employee_id: str | None = None
) -> list[Asset]:
    target = resolve_target(who, employee_id)
    rows = conn.execute(
        "SELECT asset_tag, kind, model, assigned_on FROM assets "
        "WHERE employee_id = %s ORDER BY asset_tag",
        (target,),
    ).fetchall()
    return [Asset(*row) for row in rows]
