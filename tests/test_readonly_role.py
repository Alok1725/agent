import psycopg
import pytest
from psycopg import errors


DENIED = (errors.InsufficientPrivilege, errors.ReadOnlySqlTransaction)


def test_the_readonly_login_can_read_employee_data(readonly_url):
    with psycopg.connect(readonly_url) as conn:
        assert conn.execute("SELECT count(*) FROM employees").fetchone() == (5,)


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO employees VALUES ('E999', 'x', 'x@x.example', 'x', 'hr')",
        "UPDATE leave_balances SET used = 0",
        "DELETE FROM employees",
        "TRUNCATE employees CASCADE",
        "DROP TABLE employees CASCADE",
        "CREATE TABLE extra (id int)",
        "SELECT * FROM policy_chunks",
    ],
)
def test_the_readonly_login_can_do_nothing_else(readonly_url, statement):
    with psycopg.connect(readonly_url, autocommit=True) as conn:
        with pytest.raises(DENIED):
            conn.execute(statement)
        # Read-only mode is only a default the user can switch off. Permissions are
        # the second layer: they still refuse.
        conn.execute("SET default_transaction_read_only = off")
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(statement)


def password_hash(conn, role):
    row = conn.execute("SELECT rolpassword FROM pg_authid WHERE rolname = %s", (role,)).fetchone()
    return row[0] if row else None


def test_tests_never_touch_the_real_readonly_login(employees, request):
    """Roles belong to the whole Postgres server, so a test that reuses the real
    login's name silently changes its password for the real database too."""
    before = password_hash(employees, "helpdesk_readonly")

    request.getfixturevalue("readonly_url")  # sets up the login the tests use

    assert password_hash(employees, "helpdesk_readonly") == before
