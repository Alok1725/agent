"""Shared test fixtures."""

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app.config import Settings


@pytest.fixture
def db():
    """A connection to an empty test database, separate from the real one."""
    url = Settings().database_url
    try:
        with psycopg.connect(url, autocommit=True, connect_timeout=3) as admin:
            if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'helpdesk_test'").fetchone():
                admin.execute("CREATE DATABASE helpdesk_test")
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running: docker compose up -d")

    with psycopg.connect(make_conninfo(url, dbname="helpdesk_test"), autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS policy_chunks")
        yield conn
