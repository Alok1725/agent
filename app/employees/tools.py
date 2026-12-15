"""The text the agent reads when it asks about an employee.

Refusals and mistakes are returned as plain sentences, not raised, so the model can
pass them on to the user.
"""

import psycopg

from app.employees.access import Identity


def leave_balance_text(
    conn: psycopg.Connection, who: Identity, employee_id: str | None = None
) -> str:
    return ""
