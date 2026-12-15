"""Leftover abilities that every Postgres login gets by default, removed."""

import psycopg
import pytest
from psycopg import errors
from psycopg.conninfo import make_conninfo

LOGINS = ["readonly_url", "app_url"]


@pytest.mark.parametrize("login", LOGINS)
def test_no_temporary_tables(request, login):
    with psycopg.connect(request.getfixturevalue(login), autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("CREATE TEMP TABLE scratch (i int)")


@pytest.mark.parametrize("login", LOGINS)
@pytest.mark.parametrize("other_database", ["postgres", "template1"])
def test_no_connecting_to_other_databases(request, login, other_database):
    url = make_conninfo(request.getfixturevalue(login), dbname=other_database)
    with pytest.raises(psycopg.OperationalError, match="permission denied"):
        psycopg.connect(url, connect_timeout=3).close()
