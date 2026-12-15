"""The chat's own database login: policy search and login lookup, nothing more."""

import psycopg
import pytest
from psycopg import errors

from app.employees.access import Identity
from app.employees.login import login
from app.rag.store import hybrid_search


def test_the_app_login_can_search_policies_and_log_people_in(app_url):
    with psycopg.connect(app_url) as conn:
        assert hybrid_search(conn, "annual leave", [1, 0, 0]) == []  # empty table, but allowed
        assert login(conn, "E101") == Identity("E101", "hr")


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT name FROM employees",
        "SELECT email FROM employees",
        "SELECT * FROM employees",
        "SELECT * FROM leave_balances",
        "SELECT * FROM assets",
        "INSERT INTO policy_chunks (document, section, content, embedding) VALUES ('x', 'x', 'x', '[1,0,0]')",
        "DELETE FROM policy_chunks",
        "UPDATE employees SET role = 'hr'",
    ],
)
def test_the_app_login_can_do_nothing_else(app_url, statement):
    with psycopg.connect(app_url, autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")  # permissions must hold anyway
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(statement)
