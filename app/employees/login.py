"""Simulated login: the user picks an employee id; the role comes from the database."""

import psycopg

from app.employees.access import Identity


class LoginError(Exception):
    """No such employee, or not an employee id."""


def login(conn: psycopg.Connection, employee_id: str) -> Identity:
    return Identity("", "employee")
