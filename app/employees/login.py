"""Simulated login: the user picks an employee id; the role comes from the database."""

import psycopg

from app.employees.access import EMPLOYEE_ID, Identity


class LoginError(Exception):
    """No such employee, or not an employee id."""


def login(conn: psycopg.Connection, employee_id: str) -> Identity:
    """Look the employee up. The user never chooses their own role."""
    employee_id = employee_id.strip().upper()
    if not EMPLOYEE_ID.fullmatch(employee_id):
        raise LoginError("Not an employee id such as E102")
    row = conn.execute("SELECT role FROM employees WHERE id = %s", (employee_id,)).fetchone()
    if row is None:
        raise LoginError(f"No employee {employee_id}")
    return Identity(employee_id, row[0])
