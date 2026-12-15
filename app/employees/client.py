"""Connect the agent to the employee MCP server and turn its tools into agent tools.

langchain-mcp-adapters would do this, but its current release needs MCP 1.x, so this is
a small adapter of our own.
"""

import os
import sys
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

from langchain_core.tools import BaseTool, StructuredTool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.employees.access import Identity

ROOT = Path(__file__).parents[2]


def server_environment(who: Identity, readonly_database_url: str) -> dict[str, str]:
    """Everything the server process is given. The MCP library adds a fixed list of
    harmless variables (PATH, SYSTEMROOT, ...), but nothing else from this process:
    no API keys and no owner login."""
    return {
        "EMPLOYEE_ID": who.employee_id,
        "EMPLOYEE_ROLE": who.role,
        "READONLY_DATABASE_URL": readonly_database_url,
    }


@asynccontextmanager
async def open_employee_tools(
    who: Identity, base_env: Mapping[str, str] | None = None
) -> AsyncIterator[list[BaseTool]]:
    """Start the employee MCP server for one logged-in user and yield its tools.

    The server process lives as long as this block, so one chat session reuses it.
    """
    env = {
        **(os.environ if base_env is None else base_env),
        # Set last, so nothing already in the environment can replace the login.
        "EMPLOYEE_ID": who.employee_id,
        "EMPLOYEE_ROLE": who.role,
    }
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "app.employees.mcp_server"], env=env, cwd=ROOT
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        listed = await session.list_tools()
        yield [_as_agent_tool(session, tool) for tool in listed.tools]


def _as_agent_tool(session: ClientSession, tool) -> StructuredTool:
    """Describe the server's tool to the model exactly as the server describes it."""

    async def call(**arguments) -> str:
        result = await session.call_tool(tool.name, arguments)
        text = "\n".join(part.text for part in result.content if part.type == "text")
        return f"Error: {text}" if result.is_error else text

    return StructuredTool.from_function(
        coroutine=call,
        name=tool.name,
        description=tool.description or "",
        args_schema=tool.input_schema,  # the JSON schema the server published
    )
