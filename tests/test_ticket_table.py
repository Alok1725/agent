"""Tickets in Postgres, filed through a login that can only add them."""

import psycopg
import pytest
from psycopg import errors

from app.employees.setup import load_sample_data
from app.tickets.store import PostgresTicketStore


def store_for(url):
    """A fresh store with its own connection each time, as after a restart."""
    return PostgresTicketStore(lambda: psycopg.connect(url))


def test_ticket_numbers_keep_counting_after_a_restart(tickets_url):
    first = store_for(tickets_url).create("E102", "it", "VPN drops", "")
    second = store_for(tickets_url).create("E103", "hr", "Payslip missing", "March")

    assert (first.id, second.id) == ("TCK-1001", "TCK-1002")


def test_a_ticket_is_stored_with_who_raised_it(tickets_url, employees):
    store_for(tickets_url).create("E102", "it", "VPN drops", "On hotel Wi-Fi")

    rows = employees.execute("SELECT employee_id, category, summary, details FROM tickets").fetchall()
    assert rows == [("E102", "it", "VPN drops", "On hotel Wi-Fi")]


def test_reloading_the_sample_data_keeps_the_tickets(tickets_url, employees):
    store_for(tickets_url).create("E102", "it", "VPN drops", "")

    load_sample_data(employees)  # what setup (and every Docker start) does

    assert employees.execute("SELECT count(*) FROM tickets").fetchone() == (1,)


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT summary FROM tickets",
        "SELECT * FROM tickets",
        "UPDATE tickets SET summary = 'changed'",
        "DELETE FROM tickets",
        "INSERT INTO tickets (number, employee_id, category, summary) "
        "OVERRIDING SYSTEM VALUE VALUES (1, 'E101', 'it', 'x')",
        "SELECT * FROM employees",
        "DROP TABLE tickets",
    ],
)
def test_the_tickets_login_can_do_nothing_else(tickets_url, statement):
    with psycopg.connect(tickets_url, autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")  # permissions must hold anyway
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(statement)
