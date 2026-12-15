import pytest

from app.employees.access import Identity
from app.employees.setup import create_tables, load_sample_data
from app.employees.tools import equipment_text, leave_balance_text, profile_text

EMPLOYEE = Identity("E102", "employee")
HR = Identity("E101", "hr")


@pytest.fixture
def employees(db):
    create_tables(db)
    load_sample_data(db)
    return db


def test_leave_balance_is_written_for_the_model_to_read(employees):
    assert leave_balance_text(employees, EMPLOYEE) == (
        "Leave balance for E102:\n"
        "- annual: 15 of 24 days left (9 used)\n"
        "- sick: 10 of 12 days left (2 used)"
    )


def test_a_refusal_is_a_plain_sentence(employees):
    assert leave_balance_text(employees, EMPLOYEE, "E103") == (
        "You are not allowed to view that employee's records."
    )


def test_a_malformed_id_is_explained(employees):
    assert leave_balance_text(employees, HR, "103") == (
        "That is not a valid employee ID. IDs look like E102."
    )


def test_a_missing_employee_is_reported_to_hr(employees):
    assert leave_balance_text(employees, HR, "E999") == "No record found for E999."


def test_asking_for_a_missing_employee_looks_like_a_refusal_to_everyone_else(employees):
    # An employee must not be able to find out which ids exist.
    assert leave_balance_text(employees, EMPLOYEE, "E999") == (
        "You are not allowed to view that employee's records."
    )


def test_profile_is_one_line(employees):
    assert profile_text(employees, EMPLOYEE) == (
        "E102: Rahul Verma, Engineering, rahul.verma@lumora.example"
    )


def test_equipment_lists_each_item(employees):
    assert equipment_text(employees, HR, "E105") == (
        "Equipment assigned to E105:\n"
        "- laptop ThinkPad T14 (LUM-L-0105), assigned 2024-09-23\n"
        "- phone Pixel 8 (LUM-P-0105), assigned 2024-09-23"
    )


@pytest.mark.parametrize("tool", [leave_balance_text, profile_text, equipment_text])
def test_every_tool_applies_the_same_rules(employees, tool):
    assert tool(employees, EMPLOYEE, "E103") == "You are not allowed to view that employee's records."
    assert tool(employees, EMPLOYEE, "E999") == "You are not allowed to view that employee's records."
    assert tool(employees, HR, "E1; DROP") == "That is not a valid employee ID. IDs look like E102."
    assert tool(employees, HR, "E999").endswith("E999.")
