"""Create the tables, sample data and the database logins (run as the owner):
python -m app.employees.setup
"""

from pathlib import Path

import psycopg
from psycopg import sql

from app.config import Settings
from app.memory import CHECKPOINT_TABLES, create_checkpoint_tables
from app.rag.embeddings import EMBEDDING_DIMENSIONS
from app.rag.store import create_schema

HERE = Path(__file__).parent
READONLY_ROLE = "helpdesk_readonly"
READONLY_TABLES = ("employees", "leave_balances", "assets")
APP_ROLE = "helpdesk_app"
MEMORY_ROLE = "helpdesk_memory"
TICKETS_ROLE = "helpdesk_tickets"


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
    """The chat's login: search the policies and look up a role at login, nothing else.

    Names, emails, leave and equipment are only reachable through the MCP server.
    """
    create_login(conn, role_name, password)
    role = sql.Identifier(role_name)
    conn.execute(sql.SQL("GRANT SELECT ON policy_chunks TO {role}").format(role=role))
    # Column-level grant: the id and role columns only.
    conn.execute(sql.SQL("GRANT SELECT (id, role) ON employees TO {role}").format(role=role))


def create_memory_role(conn: psycopg.Connection, password: str, role_name: str = MEMORY_ROLE) -> None:
    """The conversation memory's login: read and write the saved conversations, nothing else.

    Run create_checkpoint_tables first. This is the only login that writes, so it is not
    read-only by default; the grants below are all it can touch.
    """
    create_login(conn, role_name, password)
    role = sql.Identifier(role_name)
    conn.execute(sql.SQL("ALTER ROLE {role} SET default_transaction_read_only = off").format(role=role))
    for table in CHECKPOINT_TABLES:
        conn.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO {role}").format(
                table=sql.Identifier(table), role=role
            )
        )


def create_tickets_role(conn: psycopg.Connection, password: str, role_name: str = TICKETS_ROLE) -> None:
    """The ticket store's login: add a ticket and read back its number, nothing else.

    It cannot read tickets: their summaries may hold personal details.
    """
    create_login(conn, role_name, password)
    role = sql.Identifier(role_name)
    conn.execute(sql.SQL("ALTER ROLE {role} SET default_transaction_read_only = off").format(role=role))
    conn.execute(
        sql.SQL("GRANT INSERT (employee_id, category, summary, details) ON tickets TO {role}").format(role=role)
    )
    # INSERT ... RETURNING number needs to read that one column.
    conn.execute(sql.SQL("GRANT SELECT (number) ON tickets TO {role}").format(role=role))


def lock_down_database(conn: psycopg.Connection, role_names: list[str]) -> None:
    """Remove what every login gets by default, then let only the named logins connect.

    By default any login may connect to every database and create temporary tables in it.
    """
    database = sql.Identifier(conn.info.dbname)
    conn.execute(sql.SQL("REVOKE ALL ON DATABASE {db} FROM PUBLIC").format(db=database))
    for role_name in role_names:
        conn.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {db} TO {role}").format(
                db=database, role=sql.Identifier(role_name)
            )
        )
    # Postgres's own databases: only the owner needs them.
    for other in ("postgres", "template1"):
        conn.execute(sql.SQL("REVOKE CONNECT ON DATABASE {db} FROM PUBLIC").format(db=sql.Identifier(other)))


def main() -> None:
    settings = Settings()
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        create_tables(conn)
        create_schema(conn, dimensions=EMBEDDING_DIMENSIONS)  # the policy table
        load_sample_data(conn)
        create_readonly_role(conn, settings.readonly_password, settings.readonly_role)
        create_app_role(conn, settings.app_password, settings.app_role)
        create_checkpoint_tables(settings.database_url)
        create_memory_role(conn, settings.memory_password, settings.memory_role)
        create_tickets_role(conn, settings.tickets_password, settings.tickets_role)
        logins = [settings.readonly_role, settings.app_role, settings.memory_role, settings.tickets_role]
        lock_down_database(conn, logins)
    print("Tables, sample data and the read-only, app, memory and tickets logins are ready.")


if __name__ == "__main__":
    main()
