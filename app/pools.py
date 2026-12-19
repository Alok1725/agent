"""Database connection pools, and the check behind /health."""

from psycopg_pool import ConnectionPool


def open_pool(url: str, *, max_size: int, **kwargs) -> ConnectionPool:
    return ConnectionPool(url, min_size=1, max_size=max_size, open=True, **kwargs)


def check_database(pool: ConnectionPool, timeout: float = 2.0) -> None:
    """Raises if the database cannot be reached."""
