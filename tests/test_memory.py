"""Conversation memory in Postgres, used through its own least-privilege login."""

import asyncio

import psycopg
import pytest
from langchain_core.messages import AIMessage
from psycopg import errors

from app.agent import build_agent
from app.conversation import ask
from app.employees.access import Identity
from app.memory import open_memory
from app.tickets.store import TicketStore
from app.tickets.tool import make_ticket_tool
from tests.fakes import RecordingFakeModel

ME = Identity("E102", "employee")
CONFIG = {"configurable": {"thread_id": "E102/conversation-1"}}


def one_turn(memory_url, model, text, tools=()):
    """A fresh saver and agent each time, as after a server restart."""
    with open_memory(memory_url) as memory:
        agent = build_agent(model, memory, tools=list(tools), user=ME)
        return asyncio.run(ask(agent, CONFIG, text))


def test_a_conversation_survives_a_restart(memory_url):
    model = RecordingFakeModel(messages=iter([AIMessage("You get 12 sick days."), AIMessage("Yes.")]))

    one_turn(memory_url, model, "How many sick days do I get?")
    one_turn(memory_url, model, "Per calendar year?")

    second_call = " ".join(str(m.content) for m in model.seen[1])
    assert "How many sick days do I get?" in second_call


def test_a_ticket_waiting_for_yes_survives_a_restart(memory_url):
    store = TicketStore()
    ticket_call = AIMessage("", tool_calls=[{
        "name": "create_ticket", "args": {"category": "it", "summary": "Laptop will not boot"}, "id": "c1",
    }])
    model = RecordingFakeModel(messages=iter([ticket_call, AIMessage("Ticket TCK-1001 is open.")]))
    tools = [make_ticket_tool(ME, store)]

    one_turn(memory_url, model, "Raise a ticket, my laptop will not boot", tools)
    answer = one_turn(memory_url, model, "yes", tools)

    assert answer == "Ticket TCK-1001 is open."
    assert [t.employee_id for t in store.tickets] == ["E102"]


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM employees",
        "SELECT id FROM employees",
        "SELECT * FROM policy_chunks",
        "DROP TABLE checkpoints",
        "CREATE TABLE stolen (x int)",
    ],
)
def test_the_memory_login_can_do_nothing_else(memory_url, statement):
    with psycopg.connect(memory_url, autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")  # permissions must hold anyway
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(statement)
