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
