"""The create_ticket tool. It pauses for the user's yes before anything is filed.

The pause is LangGraph's interrupt: the graph stops inside the tool, its state is saved
in the checkpointer, and the user's next message resumes it. So confirmation is enforced
by code. A model talked into raising tickets (by a user or a poisoned document) still
cannot file one without the user's yes.
"""

import logging
import re
from typing import Annotated, Literal

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from app.employees.access import Identity
from app.logs import log_event
from app.tickets.store import TicketStore

logger = logging.getLogger(__name__)

# Whole replies only: "yes? wait, no" or "not yes" must not count.
_YES = {"yes", "y", "yes please", "yes create it", "confirm", "go ahead", "ok", "okay", "sure"}

DECLINED_REPLY = "OK, I have not raised a ticket."

CANCELLED = (
    "The user did not say yes, so no ticket was created. Respect that: do not ask them to "
    "confirm again unless they bring it up."
)


def is_confirmation(reply: str) -> bool:
    words = re.sub(r"[^\w\s]", " ", str(reply).casefold())  # spoken "Yes." or typed "yes!"
    return " ".join(words.split()) in _YES


class TicketRequest(BaseModel):
    # No employee field: whose ticket it is comes from the login, never from the model.
    category: Literal["hr", "it"] = Field(description="hr for people topics, it for technology")
    summary: str = Field(max_length=120, description="One line naming the problem")
    details: str = Field(default="", max_length=1000, description="What the user said about it")
    # Filled in by LangGraph, hidden from the model: which tool call this answers.
    tool_call_id: Annotated[str, InjectedToolCallId]


def confirmation_prompt(category: str, summary: str, details: str) -> str:
    lines = [f"I can raise this {category.upper()} ticket for you:", f"Summary: {summary}"]
    if details:
        lines.append(f"Details: {details}")
    lines.append("Shall I create it? Reply yes to confirm; anything else cancels.")
    return "\n".join(lines)


def make_ticket_tool(who: Identity, store: TicketStore) -> StructuredTool:
    def create_ticket(category: str, summary: str, tool_call_id: str, details: str = ""):
        # Pauses here. On resume, interrupt() returns the user's reply.
        reply = interrupt({"prompt": confirmation_prompt(category, summary, details)})
        if not is_confirmation(reply):
            log_event(logger, "ticket_declined", category=category)
            # The reply is written by code and the turn ends: the model, left to answer,
            # kept asking the user to confirm after they had said no.
            return Command(update={"messages": [
                ToolMessage(CANCELLED, tool_call_id=tool_call_id),
                AIMessage(DECLINED_REPLY),
            ]})
        ticket = store.create(who.employee_id, category, summary, details)
        # Number and category only: the summary is the user's own words.
        log_event(logger, "ticket_created", ticket=ticket.id, category=category)
        return f"Created ticket {ticket.id} ({category.upper()}) for {who.employee_id}: {summary}"

    return StructuredTool.from_function(
        create_ticket,
        name="create_ticket",
        args_schema=TicketRequest,
        description=(
            "Raise an HR or IT support ticket for the logged-in user, when they ask for one "
            "or the policies say to raise one. Call it directly: the app asks the user to confirm."
        ),
    )
