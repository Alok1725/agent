import pytest

from app.employees.access import AccessDenied, Identity
from app.employees.queries import LeaveBalance, get_leave_balance
from app.employees.setup import create_tables, load_sample_data

EMPLOYEE = Identity("E102", "employee")
HR = Identity("E101", "hr")


@pytest.fixture
def employees(db):
    """The test database with the sample employees loaded."""
    create_tables(db)
    load_sample_data(db)
    return db


def test_an_employee_sees_their_own_leave_balance(employees):
    assert get_leave_balance(employees, EMPLOYEE) == [
        LeaveBalance("annual", entitled=24, used=9, remaining=15),
        LeaveBalance("sick", entitled=12, used=2, remaining=10),
    ]


def test_hr_sees_another_employees_leave_balance(employees):
    annual, _sick = get_leave_balance(employees, HR, "E103")

    assert annual == LeaveBalance("annual", entitled=24, used=14, remaining=10)


def test_an_employee_cannot_read_a_colleagues_balance(employees):
    with pytest.raises(AccessDenied):
        get_leave_balance(employees, EMPLOYEE, "E103")


def test_hr_gets_nothing_for_an_employee_that_does_not_exist(employees):
    assert get_leave_balance(employees, HR, "E999") == []
