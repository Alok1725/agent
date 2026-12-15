"""Create the employee tables, sample data and the read-only login:
python -m app.employees.setup
"""

from pathlib import Path

import psycopg
from psycopg import sql

from app.config import Settings

HERE = Path(__file__).parent
READONLY_ROLE = "helpdesk_readonly"
READONLY_TABLES = ("employees", "leave_balances", "assets")
APP_ROLE = "helpdesk_app"


def create_tables(conn: psycopg.Connection) -> None:
    conn.execute((HERE / "schema.sql").read_text(encoding="utf-8"))


def load_sample_data(conn: psycopg.Connection) -> None:
    """Replace the employee data with the sample data."""
    conn.execute((HERE / "seed.sql").read_text(encoding="utf-8"))


def create_login(conn: psycopg.Connection, role_name: str, password: str) -> None:
    """A database login with no access yet, read-only by default."""
    role = sql.Identifier(role_name)
    # Role names and passwords can't be query parameters, so they are quoted safely.
    conn.execute(
        sql.SQL(
            """
            DO $$ BEGIN
                IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = {name}) THEN
                    CREATE ROLE {role} LOGIN;
                END IF;
            END $$
            """
        ).format(name=sql.Literal(role_name), role=role)
    )
    conn.execute(
        sql.SQL("ALTER ROLE {role} WITH LOGIN PASSWORD {password} NOSUPERUSER NOCREATEDB NOCREATEROLE").format(
            role=role, password=sql.Literal(password)
        )
    )
    conn.execute(sql.SQL("ALTER ROLE {role} SET default_transaction_read_only = on").format(role=role))


def create_readonly_role(
    conn: psycopg.Connection, password: str, role_name: str = READONLY_ROLE
) -> None:
    """The MCP server's login: it can read the employee tables and nothing else."""
    create_login(conn, role_name, password)
    for table in READONLY_TABLES:
        conn.execute(
            sql.SQL("GRANT SELECT ON {table} TO {role}").format(
                table=sql.Identifier(table), role=sql.Identifier(role_name)
            )
        )


def create_app_role(conn: psycopg.Connection, password: str, role_name: str = APP_ROLE) -> None:
    create_login(conn, role_name, password)


def main() -> None:
    settings = Settings()
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        create_tables(conn)
        load_sample_data(conn)
        create_readonly_role(conn, settings.readonly_password, settings.readonly_role)
    print("Employee tables, sample data and read-only login are ready.")


if __name__ == "__main__":
    main()
