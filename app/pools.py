"""Database connection pools, and the check behind /health.

A pool keeps a few connections open and lends them out, which is much faster than
connecting for every request.
"""

from psycopg_pool import ConnectionPool


def open_pool(url: str, *, max_size: int, **kwargs) -> ConnectionPool:
    # check: test each connection before lending it. When the database restarts, every
    # open connection dies; without this the next request would get a dead one and fail.
    return ConnectionPool(
        url, min_size=1, max_size=max_size, open=True, check=ConnectionPool.check_connection, **kwargs
    )


def check_database(pool: ConnectionPool, timeout: float = 2.0) -> None:
    """Raises if the database cannot be reached within the timeout."""
    with pool.connection(timeout=timeout) as conn:
        conn.execute("SELECT 1")
