"""A mock ticket system, kept in memory. monday.com or a real helpdesk would replace it."""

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
