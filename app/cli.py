"""Chat with the agent in the terminal: python -m app.cli"""

import sys
import uuid

from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver
from psycopg_pool import ConnectionPool

from app.agent import build_agent
from app.config import Settings
from app.rag.embeddings import Embedder
from app.rag.store import hybrid_search
from app.rag.tool import make_search_tool


def main() -> None:
    # The Windows console defaults to a narrow encoding that crashes on characters
    # such as a no-break space, which models often produce.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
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
    embedder = Embedder()

    # A pool keeps a few database connections open and lends them out, which is
    # much faster than reconnecting for every search.
    with ConnectionPool(settings.database_url, min_size=1, max_size=4, open=True) as pool:

        def search(question: str):
            vector = embedder.embed_question(question)
            with pool.connection() as conn:
                return hybrid_search(conn, question, vector)

        # Memory lives in RAM for now; Postgres replaces it later.
        agent = build_agent(model, InMemorySaver(), tools=[make_search_tool(search)])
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
