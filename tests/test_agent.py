"""Uses a fake model, so it needs no API key and no network."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent import build_agent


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
