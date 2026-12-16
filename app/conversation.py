"""One turn of a conversation, shared by the terminal chat, the web chat and voice.

If the agent is paused waiting for a confirmation (a ticket), the user's message is the
reply to that question, not a new question.
"""

from langgraph.types import Command

from app.guardrails.pii import redact


async def ask(agent, config, text: str) -> str:
    state = await agent.aget_state(config)
    if state.interrupts:
        result = await agent.ainvoke(Command(resume=text), config)
    else:
        result = await agent.ainvoke({"messages": [("user", text)]}, config)
    if result.get("__interrupt__"):
        # Our own question, written by code. It skips the output guard, so redact here.
        return redact(result["__interrupt__"][0].value["prompt"])
    return result["messages"][-1].text
