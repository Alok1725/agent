"""The agent, written as a LangGraph graph.

For now the graph has a single step: send the conversation to the model.
Document search, employee data and guardrails get added as more steps and tools.
"""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph

SYSTEM_PROMPT = (
    "You are an HR and IT helpdesk assistant for company employees. "
    "You do not yet have access to company policy documents or employee records, "
    "so never invent policies, numbers or personal data. Say that you don't know."
)


def build_agent(model: BaseChatModel, checkpointer: BaseCheckpointSaver, tools=()):
    def call_model(state: MessagesState):
        # The system prompt is added on every call and not stored in the history.
        reply = model.invoke([SystemMessage(SYSTEM_PROMPT), *state["messages"]])
        return {"messages": [reply]}  # LangGraph appends this to the history

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_edge(START, "model")
    graph.add_edge("model", END)
    return graph.compile(checkpointer=checkpointer)
