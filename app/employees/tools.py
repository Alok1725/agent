"""The text the agent reads when it asks about an employee.

Refusals and mistakes are returned as plain sentences, not raised, so the model can
pass them on to the user.
"""

from collections.abc import Callable

import psycopg

from app.employees.access import AccessDenied, Identity, InvalidEmployeeId, resolve_target
from app.employees.queries import get_assets, get_leave_balance, get_profile

REFUSAL = "You are not allowed to view that employee's records."
INVALID_ID = "That is not a valid employee ID. IDs look like E102."


def _guarded(who: Identity, employee_id: str | None, build: Callable[[str], str]) -> str:
    """Check access first; `build` only runs for an allowed, well-formed target."""
    try:
        return build(resolve_target(who, employee_id))
    except AccessDenied:
        # The same sentence whether or not the employee exists, so nobody can probe ids.
        return REFUSAL
    except InvalidEmployeeId:
        return INVALID_ID


def leave_balance_text(
    conn: psycopg.Connection, who: Identity, employee_id: str | None = None
) -> str:
    def build(target: str) -> str:
        balances = get_leave_balance(conn, who, target)
        if not balances:
            return f"No record found for {target}."
        lines = [
            f"- {b.leave_type}: {b.remaining} of {b.entitled} days left ({b.used} used)"
            for b in balances
        ]
        return f"Leave balance for {target}:\n" + "\n".join(lines)

    return _guarded(who, employee_id, build)


def profile_text(conn: psycopg.Connection, who: Identity, employee_id: str | None = None) -> str:
    def build(target: str) -> str:
        profile = get_profile(conn, who, target)
        if profile is None:
            return f"No record found for {target}."
        return f"{profile.employee_id}: {profile.name}, {profile.department}, {profile.email}"

    return _guarded(who, employee_id, build)


def equipment_text(conn: psycopg.Connection, who: Identity, employee_id: str | None = None) -> str:
    def build(target: str) -> str:
        assets = get_assets(conn, who, target)
        if not assets:
            return f"No equipment found for {target}."
        lines = [
            f"- {a.kind} {a.model} ({a.asset_tag}), assigned {a.assigned_on.isoformat()}"
            for a in assets
        ]
        return f"Equipment assigned to {target}:\n" + "\n".join(lines)

    return _guarded(who, employee_id, build)
