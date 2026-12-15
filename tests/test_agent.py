"""Uses a fake model, so it needs no API key and no network."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent import build_agent
from app.rag.chunking import Chunk
from app.rag.tool import make_search_tool


def test_history_is_kept_per_conversation():
    replies = iter([AIMessage("one"), AIMessage("two"), AIMessage("three")])
    agent = build_agent(GenericFakeChatModel(messages=replies), InMemorySaver())
    first = {"configurable": {"thread_id": "a"}}
    other = {"configurable": {"thread_id": "b"}}

    agent.invoke({"messages": [("user", "hi")]}, first)
    same = agent.invoke({"messages": [("user", "again")]}, first)
    fresh = agent.invoke({"messages": [("user", "hello")]}, other)

    assert [m.text for m in same["messages"]] == ["hi", "one", "again", "two"]
    assert [m.text for m in fresh["messages"]] == ["hello", "three"]


class ToolCallingFakeModel(GenericFakeChatModel):
    """A scripted model that accepts tools, like a real chat model does."""

    def bind_tools(self, tools, **kwargs):
        return self


def test_agent_searches_then_answers_from_the_results():
    searched = []

    def fake_search(question):
        searched.append(question)
        return [Chunk("Leave Policy", "Sick leave", "12 days a year.")]

    ask_for_search = AIMessage(
        "", tool_calls=[{"name": "search_policies", "args": {"question": "sick days"}, "id": "call_1"}]
    )
    answer = AIMessage("12 days (Leave Policy > Sick leave).")
    agent = build_agent(
        ToolCallingFakeModel(messages=iter([ask_for_search, answer])),
        InMemorySaver(),
        tools=[make_search_tool(fake_search)],
    )

    result = agent.invoke({"messages": [("user", "How many sick days?")]}, {"configurable": {"thread_id": "t"}})

    assert searched == ["sick days"]
    # The tool's result is in the history, so the model could read it before answering.
    assert result["messages"][2].content == "Source: Leave Policy > Sick leave\n12 days a year."
    assert result["messages"][-1].text == "12 days (Leave Policy > Sick leave)."
