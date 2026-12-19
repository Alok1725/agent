"""The pools have to survive the database restarting, and /health has to notice when it is down."""

import time

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app.pools import check_database, open_pool


def test_a_reachable_database_passes_the_check(test_database_url):
    with open_pool(test_database_url, max_size=1) as pool:
        check_database(pool)


def test_an_unreachable_database_fails_the_check_quickly():
    # Port 1: nothing listens there, like a stopped database container.
    with open_pool(make_conninfo("postgresql://nobody@127.0.0.1:1/none"), max_size=1) as pool:
        started = time.perf_counter()
        with pytest.raises(Exception):
            check_database(pool, timeout=1)
        assert time.perf_counter() - started < 5  # Docker's health check gives up after 5 s


def test_a_connection_the_database_dropped_is_not_lent_out(test_database_url):
    # What a database restart does to every open connection.
    with open_pool(test_database_url, max_size=1) as pool:
        with pool.connection() as conn:
            pid = conn.info.backend_pid
        with psycopg.connect(test_database_url, autocommit=True) as owner:
            owner.execute("SELECT pg_terminate_backend(%s)", (pid,))

        with pool.connection() as conn:  # without a check on lending, this one is dead
            assert conn.execute("SELECT 1").fetchone() == (1,)
