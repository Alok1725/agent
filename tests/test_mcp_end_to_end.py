"""Starts the server as a real subprocess and talks to it like an MCP client does."""

import asyncio
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


ROOT = Path(__file__).parent.parent


def ask(env, tool, arguments=None) -> str:
    async def run():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "app.employees.mcp_server"], env=env, cwd=ROOT
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool, arguments or {})
                return result.content[0].text

    return asyncio.run(run())


def test_an_employee_session_answers_for_that_employee(server_env):
    env = {**server_env, "EMPLOYEE_ID": "E102", "EMPLOYEE_ROLE": "employee"}

    assert "annual: 15 of 24" in ask(env, "get_leave_balance")
    assert ask(env, "get_employee_profile", {"employee_id": "E101"}) == (
        "You are not allowed to view that employee's records."
    )


def test_the_server_refuses_to_start_without_a_login(server_env):
    env = {k: v for k, v in server_env.items() if not k.startswith("EMPLOYEE_")}

    run = subprocess.run(
        [sys.executable, "-m", "app.employees.mcp_server"], env=env, cwd=ROOT,
        capture_output=True, text=True, timeout=30, input="",
    )

    assert run.returncode != 0
    assert "Refusing to start" in run.stderr
    assert run.stdout == ""  # stdout belongs to the protocol; nothing else may be written


def test_extra_arguments_cannot_smuggle_in_an_identity(server_env):
    env = {**server_env, "EMPLOYEE_ID": "E102", "EMPLOYEE_ROLE": "employee"}

    for sneaky in ({"role": "hr"}, {"employee_role": "hr"}, {"who": "E101"}, {"EMPLOYEE_ROLE": "hr"}):
        text = ask(env, "get_employee_profile", {"employee_id": "E103", **sneaky})
        assert "Anita" not in text, sneaky
        assert "anita.rao" not in text, sneaky


def test_the_server_never_falls_back_to_the_env_file(server_env):
    # The working folder holds a .env with the owner login. Without an explicit
    # read-only connection the server must refuse, not read that file.
    env = {k: v for k, v in server_env.items() if k not in ("READONLY_DATABASE_URL", "DATABASE_URL")}
    env |= {"EMPLOYEE_ID": "E102", "EMPLOYEE_ROLE": "employee"}

    run = subprocess.run(
        [sys.executable, "-m", "app.employees.mcp_server"], env=env, cwd=ROOT,
        capture_output=True, text=True, timeout=30, input="",
    )

    assert run.returncode != 0
    assert "READONLY_DATABASE_URL" in run.stderr
