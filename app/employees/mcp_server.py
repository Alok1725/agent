"""MCP server with a few narrow, read-only tools about employees.

Who is asking is fixed when the server starts (build_server) and comes from the login.
The model can only name the employee it is asking about, and access is checked in code.
"""

import os
import sys
from collections.abc import Callable

import psycopg
from mcp.server.mcpserver import MCPServer

from app.employees.access import EMPLOYEE_ID, Identity
from app.employees.tools import equipment_text, leave_balance_text, profile_text

ID_HELP = (
    "Leave employee_id out to ask about the logged-in user. "
    "Only HR users may give another employee's ID (such as E102)."
)


def build_server(who: Identity, database_url: str) -> MCPServer:
    server = MCPServer("hr-helpdesk-employees")

    def answer(text_for: Callable[..., str], employee_id: str | None) -> str:
        # A short-lived connection per call keeps the server stateless.
        with psycopg.connect(database_url) as conn:
            return text_for(conn, who, employee_id)

    @server.tool(description="Remaining and used annual and sick leave days. " + ID_HELP)
    def get_leave_balance(employee_id: str | None = None) -> str:
        return answer(leave_balance_text, employee_id)

    @server.tool(description="Name, department and work email of an employee. " + ID_HELP)
    def get_employee_profile(employee_id: str | None = None) -> str:
        return answer(profile_text, employee_id)

    @server.tool(description="Laptops and phones assigned to an employee. " + ID_HELP)
    def get_equipment(employee_id: str | None = None) -> str:
        return answer(equipment_text, employee_id)

    return server


class IdentityError(ValueError):
    """The login details given to the server are missing or invalid."""


def identity_from_env(env: dict[str, str]) -> Identity:
    """Read who is logged in from EMPLOYEE_ID and EMPLOYEE_ROLE.

    Fails closed: anything missing or unexpected stops the server, and there is no
    default role.
    """
    employee_id = env.get("EMPLOYEE_ID", "").strip().upper()
    role = env.get("EMPLOYEE_ROLE")
    if not EMPLOYEE_ID.fullmatch(employee_id):
        raise IdentityError("EMPLOYEE_ID is missing or not an employee id such as E102")
    if role not in ("employee", "hr"):
        raise IdentityError("EMPLOYEE_ROLE must be exactly 'employee' or 'hr'")
    return Identity(employee_id, role)


def main() -> None:
    """Start the server on stdio: python -m app.employees.mcp_server

    stdout carries the MCP messages, so nothing else may be printed to it.
    """
    try:
        who = identity_from_env(dict(os.environ))
    except IdentityError as error:
        sys.exit(f"Refusing to start: {error}")  # a string exit message goes to stderr
    # Only the read-only connection, given explicitly. The server never loads the app
    # settings or .env, which hold the owner login and the API key.
    database_url = os.environ.get("READONLY_DATABASE_URL")
    if not database_url:
        sys.exit("Refusing to start: READONLY_DATABASE_URL is not set")
    build_server(who, database_url).run(transport="stdio")


if __name__ == "__main__":
    main()
