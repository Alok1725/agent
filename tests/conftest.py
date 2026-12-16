"""Shared test fixtures."""

import os

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app.config import Settings
from app.employees.setup import (
    create_app_role,
    create_memory_role,
    create_readonly_role,
    create_tickets_role,
    create_tables,
    load_sample_data,
    lock_down_database,
)
from app.memory import create_checkpoint_tables
from app.rag.store import create_schema

# Roles belong to the whole Postgres server, so tests use a login of their own and
# never touch the real one.
TEST_ROLE = "helpdesk_readonly_test"
TEST_APP_ROLE = "helpdesk_app_test"
TEST_MEMORY_ROLE = "helpdesk_memory_test"
TEST_TICKETS_ROLE = "helpdesk_tickets_test"


def missing_database() -> None:
    """Skip locally, so the rest still runs. Fail in CI (GitHub sets CI=true): a skip
    there would turn a broken database setup into a quiet green check."""
    if os.environ.get("CI"):
        pytest.fail("Postgres is not reachable in CI")
    pytest.skip("Postgres is not running: docker compose up -d db")


@pytest.fixture(scope="session")
def test_database_url():
    """Create the separate test database once per run, so real data is never touched."""
    url = Settings().database_url
    try:
        with psycopg.connect(url, autocommit=True, connect_timeout=3) as admin:
            if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'helpdesk_test'").fetchone():
                admin.execute("CREATE DATABASE helpdesk_test")
    except psycopg.OperationalError:
        missing_database()
    return make_conninfo(url, dbname="helpdesk_test")


@pytest.fixture
def db(test_database_url):
    """A connection to the test database with no tables."""
    with psycopg.connect(test_database_url, autocommit=True) as conn:
        conn.execute(
            "DROP TABLE IF EXISTS policy_chunks, tickets, assets, leave_balances, employees, "
            "checkpoints, checkpoint_blobs, checkpoint_writes, checkpoint_migrations"
        )
        yield conn


@pytest.fixture
def employees(db):
    """The test database with the sample employees loaded."""
    create_tables(db)
    load_sample_data(db)
    return db


@pytest.fixture
def readonly_url(employees, test_database_url):
    """Connection string for the read-only login on the test database."""
    create_schema(employees, dimensions=3)  # the policy table, which that login must not read
    create_readonly_role(employees, "secret-for-test", TEST_ROLE)
    lock_down_database(employees, [TEST_ROLE])
    return make_conninfo(test_database_url, user=TEST_ROLE, password="secret-for-test")


@pytest.fixture
def server_env(readonly_url):
    """Environment for an MCP server process that uses the test database and test login."""
    return {**os.environ, "READONLY_DATABASE_URL": readonly_url}


@pytest.fixture
def app_url(employees, test_database_url):
    """Connection string for the chat's own login on the test database."""
    create_schema(employees, dimensions=3)
    create_app_role(employees, "app-secret-for-test", TEST_APP_ROLE)
    lock_down_database(employees, [TEST_APP_ROLE])
    return make_conninfo(test_database_url, user=TEST_APP_ROLE, password="app-secret-for-test")


@pytest.fixture
def memory_url(employees, test_database_url):
    """Connection string for the conversation memory's login on the test database."""
    create_schema(employees, dimensions=3)  # the policy table, which that login must not read
    create_checkpoint_tables(test_database_url)
    create_memory_role(employees, "memory-secret-for-test", TEST_MEMORY_ROLE)
    lock_down_database(employees, [TEST_MEMORY_ROLE])
    return make_conninfo(test_database_url, user=TEST_MEMORY_ROLE, password="memory-secret-for-test")


@pytest.fixture
def tickets_url(employees, test_database_url):
    """Connection string for the ticket store's login on the test database."""
    create_tickets_role(employees, "tickets-secret-for-test", TEST_TICKETS_ROLE)
    lock_down_database(employees, [TEST_TICKETS_ROLE])
    return make_conninfo(test_database_url, user=TEST_TICKETS_ROLE, password="tickets-secret-for-test")
