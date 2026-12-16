"""The create_ticket tool. It pauses for the user's yes before anything is filed."""

from langchain_core.tools import StructuredTool

from app.employees.access import Identity
from app.tickets.store import TicketStore


def is_confirmation(reply: str) -> bool:
    return False


def make_ticket_tool(who: Identity, store: TicketStore) -> StructuredTool:
    def create_ticket(summary: str) -> str:
        return ""

    return StructuredTool.from_function(create_ticket, name="create_ticket", description="placeholder")
