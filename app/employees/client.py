"""Connect the agent to the employee MCP server and turn its tools into agent tools."""

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from langchain_core.tools import BaseTool

from app.employees.access import Identity


@asynccontextmanager
async def open_employee_tools(
    who: Identity, base_env: Mapping[str, str] | None = None
) -> AsyncIterator[list[BaseTool]]:
    yield []
