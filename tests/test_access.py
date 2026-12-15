import pytest

from app.employees.access import AccessDenied, Identity, resolve_target

EMPLOYEE = Identity("E102", "employee")


def test_without_an_id_the_target_is_the_asker():
    assert resolve_target(EMPLOYEE) == "E102"


def test_an_employee_may_name_their_own_id():
    assert resolve_target(EMPLOYEE, "E102") == "E102"


def test_an_employee_cannot_see_someone_elses_record():
    with pytest.raises(AccessDenied):
        resolve_target(EMPLOYEE, "E103")


HR = Identity("E101", "hr")


def test_hr_can_see_anyones_record():
    assert resolve_target(HR, "E103") == "E103"
    assert resolve_target(HR) == "E101"
