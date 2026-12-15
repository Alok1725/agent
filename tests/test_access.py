import pytest

from app.employees.access import AccessDenied, Identity, InvalidEmployeeId, resolve_target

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


def test_ids_are_cleaned_up_before_use():
    assert resolve_target(HR, " e103 ") == "E103"
    assert resolve_target(EMPLOYEE, "e102") == "E102"


@pytest.mark.parametrize("bad", ["", "E1", "103", "E1023", "E102; DROP TABLE employees", "E10\n2", "ALL"])
def test_malformed_ids_are_rejected_for_everyone(bad):
    for who in (EMPLOYEE, HR):
        with pytest.raises(InvalidEmployeeId):
            resolve_target(who, bad)


def test_an_unknown_role_gets_no_extra_access():
    assert_denied = Identity("E102", "admin")  # type: ignore[arg-type]
    with pytest.raises(AccessDenied):
        resolve_target(assert_denied, "E103")
