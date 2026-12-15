import asyncio

from app.employees.access import Identity
from app.employees.client import open_employee_tools, server_environment

EMPLOYEE = Identity("E102", "employee")
HR = Identity("E101", "hr")


def use_tools(who, env, tool_name, arguments):
    async def run():
        async with open_employee_tools(who, env) as tools:
            by_name = {tool.name: tool for tool in tools}
            assert set(by_name) == {"get_leave_balance", "get_employee_profile", "get_equipment"}
            return await by_name[tool_name].ainvoke(arguments)

    return asyncio.run(run())


def test_server_tools_become_agent_tools(server_env):
    assert use_tools(EMPLOYEE, server_env, "get_leave_balance", {}).startswith("Leave balance for E102:")


def test_arguments_reach_the_server(server_env):
    assert use_tools(HR, server_env, "get_employee_profile", {"employee_id": "E103"}) == (
        "E103: Anita Rao, Engineering, anita.rao@lumora.example"
    )


def test_the_logged_in_identity_wins_over_anything_already_in_the_environment(server_env):
    planted = {**server_env, "EMPLOYEE_ID": "E101", "EMPLOYEE_ROLE": "hr"}

    assert use_tools(EMPLOYEE, planted, "get_employee_profile", {"employee_id": "E103"}) == (
        "You are not allowed to view that employee's records."
    )


def test_the_server_process_gets_only_the_login_and_the_readonly_connection(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql://owner:ownerpw@x/helpdesk")

    env = server_environment(EMPLOYEE, "postgresql://helpdesk_readonly:rp@x/helpdesk")

    # The MCP library adds a fixed list of harmless variables such as PATH; nothing else
    # from this process (API keys, the owner login) reaches the server.
    assert env == {
        "EMPLOYEE_ID": "E102",
        "EMPLOYEE_ROLE": "employee",
        "READONLY_DATABASE_URL": "postgresql://helpdesk_readonly:rp@x/helpdesk",
    }
