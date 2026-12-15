from app.employees.access import Identity, resolve_target

EMPLOYEE = Identity("E102", "employee")


def test_without_an_id_the_target_is_the_asker():
    assert resolve_target(EMPLOYEE) == "E102"
