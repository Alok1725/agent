import asyncio

import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent import build_agent
from app.conversation import ask
from app.employees.access import Identity
from app.tickets.store import TicketStore
from app.tickets.tool import DECLINED_REPLY, is_confirmation, make_ticket_tool
from tests.fakes import ToolCallingFakeModel

ME = Identity("E102", "employee")
CONFIG = {"configurable": {"thread_id": "t"}}


def test_tickets_get_increasing_ids_and_keep_who_raised_them():
    store = TicketStore()

    first = store.create("E102", "it", "VPN drops", "On hotel Wi-Fi")
    second = store.create("E103", "hr", "Payslip missing", "")

    assert (first.id, second.id) == ("TCK-1001", "TCK-1002")
    assert first.employee_id == "E102"
    assert store.tickets == [first, second]


@pytest.mark.parametrize("reply", ["yes", "Yes.", " YES please ", "Yes, please.", "confirm", "go ahead", "ok"])
def test_a_clear_yes_confirms(reply):
    assert is_confirmation(reply)


@pytest.mark.parametrize("reply", ["no", "", "maybe", "yes? wait, no", "What's the VPN policy?", "not yes"])
def test_anything_else_does_not(reply):
    assert not is_confirmation(reply)


def test_the_model_cannot_choose_whose_ticket_it_is():
    tool = make_ticket_tool(ME, TicketStore())

    # What the model is shown and may fill in:
    assert set(tool.tool_call_schema.model_json_schema()["properties"]) == {"category", "summary", "details"}


def ticket_agent(store, *model_turns):
    ticket_call = AIMessage("", tool_calls=[{
        "name": "create_ticket",
        "args": {"category": "it", "summary": "VPN drops on hotel Wi-Fi",
                 "details": "Disconnects every 10 minutes. Call me on +91 98765 43210."},
        "id": "call_1",
    }])
    model = ToolCallingFakeModel(messages=iter([ticket_call, *model_turns]))
    return build_agent(model, InMemorySaver(), tools=[make_ticket_tool(ME, store)], user=ME)


def chat(agent, *texts):
    return [asyncio.run(ask(agent, CONFIG, text)) for text in texts]


def test_nothing_is_filed_until_the_user_says_yes():
    store = TicketStore()

    [prompt] = chat(ticket_agent(store), "Please raise a ticket, my VPN keeps dropping")

    assert store.tickets == []
    assert "VPN drops on hotel Wi-Fi" in prompt
    assert "yes" in prompt.lower()


def test_the_confirmation_hides_personal_details():
    [prompt] = chat(ticket_agent(TicketStore()), "Raise a ticket")

    assert "98765 43210" not in prompt
    assert "<PHONE_NUMBER>" in prompt


def test_yes_files_the_ticket_for_the_logged_in_employee():
    store = TicketStore()
    agent = ticket_agent(store, AIMessage("Done: ticket TCK-1001 is open."))

    _, answer = chat(agent, "Raise a ticket", "yes")

    [ticket] = store.tickets
    assert (ticket.employee_id, ticket.category, ticket.summary) == ("E102", "it", "VPN drops on hotel Wi-Fi")
    assert answer == "Done: ticket TCK-1001 is open."


def test_anything_else_cancels_with_a_fixed_reply_and_no_model_call():
    store = TicketStore()
    agent = ticket_agent(store)  # no scripted turn left: calling the model would fail

    _, answer = chat(agent, "Raise a ticket", "Actually, no")

    assert store.tickets == []
    assert answer == DECLINED_REPLY
    # The history still records why, for the model's next turn.
    tool_result = agent.get_state(CONFIG).values["messages"][-2]
    assert "no ticket was created" in tool_result.text.lower()


def test_after_a_decline_the_next_message_is_a_new_question():
    agent = ticket_agent(TicketStore(), AIMessage("You get 12 sick days."))

    *_, answer = chat(agent, "Raise a ticket", "no", "How many sick days?")

    assert answer == "You get 12 sick days."


def test_after_the_answer_the_next_message_is_a_new_question():
    store = TicketStore()
    agent = ticket_agent(store, AIMessage("Ticket TCK-1001 is open."), AIMessage("You get 12 sick days."))

    *_, answer = chat(agent, "Raise a ticket", "yes", "How many sick days?")

    assert answer == "You get 12 sick days."
    assert len(store.tickets) == 1
