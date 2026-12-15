"""Shared test fixtures."""

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app.config import Settings


@pytest.fixture(scope="session")
def test_database_url():
    """Create the separate test database once per run, so real data is never touched."""
    url = Settings().database_url
    try:
        with psycopg.connect(url, autocommit=True, connect_timeout=3) as admin:
            if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'helpdesk_test'").fetchone():
                admin.execute("CREATE DATABASE helpdesk_test")
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running: docker compose up -d")
    return make_conninfo(url, dbname="helpdesk_test")


@pytest.fixture
def db(test_database_url):
    """A connection to the test database with no tables."""
    with psycopg.connect(test_database_url, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS policy_chunks, assets, leave_balances, employees")
        yield conn
