"""Chat with the agent in the terminal: python -m app.cli"""

import uuid

from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

from app.agent import build_agent
from app.config import Settings


def main() -> None:
    settings = Settings()
    if not settings.api_key or not settings.api_key.get_secret_value():
        raise SystemExit(
            f"No API key for '{settings.model_provider}'. "
            "Copy .env.example to .env and add your key."
        )

    model = init_chat_model(
        settings.model_name,
        model_provider=settings.model_provider,
        api_key=settings.api_key.get_secret_value(),
    )
    # Memory lives in RAM for now; Postgres replaces it later.
    agent = build_agent(model, InMemorySaver())
    # The thread id tells LangGraph which conversation's history to load.
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    print("HR/IT helpdesk. Type 'exit' to quit.")
    while True:
        question = input("\nYou: ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if not question:
            continue
        try:
            result = agent.invoke({"messages": [("user", question)]}, config)
        except Exception as error:  # keep the chat open if one call fails
            print(f"Error: {error}")
            continue
        print(f"Agent: {result['messages'][-1].text}")


if __name__ == "__main__":
    main()
