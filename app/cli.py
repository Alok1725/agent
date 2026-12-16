"""Chat with the agent in the terminal: python -m app.cli"""

import asyncio
import sys
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from psycopg_pool import ConnectionPool

from app.agent import build_agent
from app.config import Settings
from app.employees.client import open_employee_tools
from app.employees.login import LoginError, login
from app.guardrails.check import make_input_check
from app.guardrails.classifier import make_classifier
from app.models import build_pool
from app.rag.embeddings import Embedder
from app.rag.store import hybrid_search
from app.rag.tool import make_search_tool


async def ask(prompt: str) -> str:
    # input() blocks; running it in a thread keeps the MCP connection alive meanwhile.
    return (await asyncio.to_thread(input, prompt)).strip()


async def chat() -> None:
    settings = Settings()
    try:
        # Each pool takes turns between providers, so every free quota gets used.
        model = build_pool(settings.agent_models, settings)
        # The classifier uses its own models, with no randomness.
        classifier = build_pool(settings.classifier_models, settings, temperature=0)
    except ValueError as error:
        raise SystemExit(f"Model setup: {error}. See .env.example.") from None
    input_check = make_input_check(make_classifier(classifier))
    embedder = Embedder()

    # A pool keeps a few database connections open and lends them out, which is
    # much faster than reconnecting for every search.
    # The chat's own login: it can search policies and look up roles, nothing more.
    with ConnectionPool(settings.app_database_url, min_size=1, max_size=4, open=True) as pool:
        while True:  # simulated login: the role is looked up, never typed
            try:
                with pool.connection() as conn:
                    who = login(conn, await ask("Log in with your employee ID (E101 is HR, E102 to E105 are employees): "))
                break
            except LoginError as error:
                print(f"Login failed: {error}")
        print(f"Logged in as {who.employee_id} ({who.role}).")

        def search(question: str):
            vector = embedder.embed_question(question)
            with pool.connection() as conn:
                return hybrid_search(conn, question, vector)

        # Starts the employee MCP server for this user; it stops when the chat ends.
        async with open_employee_tools(who, settings.readonly_database_url) as employee_tools:
            tools = [make_search_tool(search), *employee_tools]
            # Memory lives in RAM for now; Postgres replaces it later.
            agent = build_agent(
                model, InMemorySaver(), tools=tools, user=who, input_check=input_check
            )
            # The thread id tells LangGraph which conversation's history to load.
            config = {"configurable": {"thread_id": str(uuid.uuid4())}}

            print("HR/IT helpdesk. Type 'exit' to quit.")
            while True:
                question = await ask("\nYou: ")
                if question.lower() in {"exit", "quit"}:
                    break
                if not question:
                    continue
                try:
                    result = await agent.ainvoke({"messages": [("user", question)]}, config)
                except Exception as error:  # keep the chat open if one call fails
                    print(f"Error: {error}")
                    continue
                print(f"Agent: {result['messages'][-1].text}")


def main() -> None:
    # Windows defaults to a narrow text encoding: output crashes on characters such as a
    # no-break space, and piped input garbles characters such as fullwidth letters, so
    # the guardrails would check garbage instead of what the user typed.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(chat())


if __name__ == "__main__":
    main()
