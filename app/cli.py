"""Chat with the agent in the terminal: python -m app.cli"""

import asyncio
import logging
import sys
import uuid

from app.config import Settings
from app.conversation import ask as ask_agent
from app.employees.login import LoginError
from app.logs import setup_logging
from app.runtime import open_agent, open_runtime


async def ask(prompt: str) -> str:
    # input() blocks; running it in a thread keeps the MCP connection alive meanwhile.
    return (await asyncio.to_thread(input, prompt)).strip()


async def chat() -> None:
    async with open_runtime(Settings()) as runtime:
        while True:
            try:
                who = runtime.login(
                    await ask("Log in with your employee ID (E101 is HR, E102 to E105 are employees): ")
                )
                break
            except LoginError as error:
                print(f"Login failed: {error}")
        print(f"Logged in as {who.employee_id} ({who.role}).")

        # Conversations are saved in Postgres; each run of the chat starts a new one.
        async with open_agent(runtime, who) as agent:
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
                    answer = await ask_agent(agent, config, question)
                except Exception as error:  # keep the chat open if one call fails
                    print(f"Error: {error}")
                    continue
                print(f"Agent: {answer}")


def main() -> None:
    # Windows defaults to a narrow text encoding: output crashes on characters such as a
    # no-break space, and piped input garbles characters such as fullwidth letters, so
    # the guardrails would check garbage instead of what the user typed.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    setup_logging(logging.WARNING)  # problems only, so they do not drown the chat
    asyncio.run(chat())


if __name__ == "__main__":
    main()
