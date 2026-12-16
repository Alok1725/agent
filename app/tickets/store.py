"""Where tickets are filed. monday.com or a real helpdesk could replace either store."""

import threading
from dataclasses import dataclass


@dataclass(frozen=True)
class Ticket:
    id: str
    employee_id: str
    category: str
    summary: str
    details: str


class TicketStore:
    """Kept in memory: for tests, where no database is needed."""

    def __init__(self, first_number: int = 1001):
        self.tickets: list[Ticket] = []
        self._next = first_number
        self._lock = threading.Lock()  # requests may arrive at the same time

    def create(self, employee_id: str, category: str, summary: str, details: str) -> Ticket:
        with self._lock:
            ticket = Ticket(f"TCK-{self._next}", employee_id, category, summary, details)
            self._next += 1
            self.tickets.append(ticket)
        return ticket


class PostgresTicketStore:
    """Kept in the tickets table, through a login that can only add tickets."""

    def __init__(self, connect):
        self._connect = connect  # e.g. pool.connection

    def create(self, employee_id: str, category: str, summary: str, details: str) -> Ticket:
        with self._connect() as conn:
            (number,) = conn.execute(
                "INSERT INTO tickets (employee_id, category, summary, details)"
                " VALUES (%s, %s, %s, %s) RETURNING number",
                (employee_id, category, summary, details),
            ).fetchone()
        return Ticket(f"TCK-{number}", employee_id, category, summary, details)
