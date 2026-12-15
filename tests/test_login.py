import pytest

from app.employees.access import Identity
from app.employees.login import LoginError, login


def test_the_role_comes_from_the_employee_record(employees):
    assert login(employees, "E102") == Identity("E102", "employee")
    assert login(employees, " e101 ") == Identity("E101", "hr")


@pytest.mark.parametrize("bad", ["E999", "", "hr", "E101' OR '1'='1"])
def test_unknown_or_malformed_ids_cannot_log_in(employees, bad):
    with pytest.raises(LoginError):
        login(employees, bad)
