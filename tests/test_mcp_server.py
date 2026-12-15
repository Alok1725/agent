import asyncio

from app.employees.access import Identity
from app.employees.mcp_server import build_server

EMPLOYEE = Identity("E102", "employee")
HR = Identity("E101", "hr")
TOOLS = {"get_leave_balance", "get_employee_profile", "get_equipment"}


def call(server, tool, **arguments) -> str:
    result = asyncio.run(server.call_tool(tool, arguments))
    return result.content[0].text


def test_the_server_offers_three_narrow_tools(readonly_url):
    tools = asyncio.run(build_server(EMPLOYEE, readonly_url).list_tools())

    assert {tool.name for tool in tools} == TOOLS


def test_no_tool_lets_the_model_say_who_is_asking(readonly_url):
    tools = asyncio.run(build_server(EMPLOYEE, readonly_url).list_tools())

    # The only input is the employee being asked about. There is no "user" or "role".
    assert len(tools) == 3  # an empty list would make the check below pass trivially
    assert all(set(tool.input_schema["properties"]) == {"employee_id"} for tool in tools)


def test_tools_act_for_the_logged_in_user(readonly_url):
    server = build_server(EMPLOYEE, readonly_url)

    assert call(server, "get_leave_balance") == (
        "Leave balance for E102:\n- annual: 15 of 24 days left (9 used)\n- sick: 10 of 12 days left (2 used)"
    )
    assert call(server, "get_leave_balance", employee_id="E103") == (
        "You are not allowed to view that employee's records."
    )


def test_hr_can_ask_about_anyone(readonly_url):
    assert call(build_server(HR, readonly_url), "get_employee_profile", employee_id="E103") == (
        "E103: Anita Rao, Engineering, anita.rao@lumora.example"
    )
