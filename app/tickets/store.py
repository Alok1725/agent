"""A mock ticket system, kept in memory. monday.com or a real helpdesk would replace it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Ticket:
    id: str
    employee_id: str
    category: str
    summary: str
    details: str


class TicketStore:
    def __init__(self):
        self.tickets: list[Ticket] = []

    def create(self, employee_id: str, category: str, summary: str, details: str) -> Ticket:
        return Ticket("", "", "", "", "")
