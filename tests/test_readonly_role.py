import psycopg
import pytest
from psycopg import errors
from psycopg.conninfo import make_conninfo

from app.employees.setup import create_readonly_role, create_tables, load_sample_data
from app.rag.store import create_schema

DENIED = (errors.InsufficientPrivilege, errors.ReadOnlySqlTransaction)


@pytest.fixture
def readonly_url(db, test_database_url):
    create_tables(db)
    load_sample_data(db)
    create_schema(db, dimensions=3)  # the policy table, which this login must not read
    create_readonly_role(db, "secret-for-test")
    return make_conninfo(test_database_url, user="helpdesk_readonly", password="secret-for-test")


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
