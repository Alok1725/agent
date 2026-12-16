"""One turn of a conversation, shared by the terminal chat, the web chat and voice.

If the agent is paused waiting for a confirmation (a ticket), the user's message is the
reply to that question, not a new question.
"""

import logging
import time

from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.types import Command

from app.agent import REMOVED_MESSAGE
from app.guardrails.pii import redact
from app.logs import log_event

logger = logging.getLogger(__name__)


async def ask(agent, config, text: str) -> str:
    started = time.perf_counter()
    state = await agent.aget_state(config)
    before = len(state.values.get("messages", []))
    if state.interrupts:
        result = await agent.ainvoke(Command(resume=text), config)
    else:
        result = await agent.ainvoke({"messages": [("user", text)]}, config)

    new = result["messages"][before:]
    paused = bool(result.get("__interrupt__"))
    log_event(
        logger,
        "turn",
        outcome=_outcome(new, paused),
        tools=[m.name for m in new if isinstance(m, ToolMessage)],
        seconds=round(time.perf_counter() - started, 2),
    )
    if paused:
        # Our own question, written by code. It skips the output guard, so redact here.
        return redact(result["__interrupt__"][0].value["prompt"])
    return result["messages"][-1].text


def _outcome(new_messages, paused: bool) -> str:
    if paused:
        return "waiting_for_confirmation"
    # The input guard swaps a blocked message for this placeholder.
    if any(isinstance(m, HumanMessage) and m.text == REMOVED_MESSAGE for m in new_messages):
        return "blocked"
    return "answered"
