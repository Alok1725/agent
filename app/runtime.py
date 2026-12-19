"""What the terminal chat, the voice check and (later) the web server share: the
models, the guardrails, the database pool, login, and an agent for one user."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from groq import Groq
from psycopg_pool import ConnectionPool

from app.agent import build_agent
from app.config import Settings
from app.employees.access import Identity
from app.employees.client import open_employee_tools
from app.employees.login import login
from app.guardrails.check import make_input_check
from app.guardrails.classifier import make_classifier
from app.memory import ThreadedPostgresSaver, open_memory
from app.models import ModelPool, build_pool
from app.pools import check_database, open_pool
from app.rag.embeddings import Embedder
from app.rag.store import hybrid_search
from app.rag.tool import make_search_tool
from app.tickets.store import PostgresTicketStore
from app.tickets.tool import make_ticket_tool
from app.voice.speech import Speaker, Transcriber


@dataclass
class Runtime:
    settings: Settings
    model: ModelPool
    input_check: object
    embedder: Embedder
    pool: ConnectionPool
    tickets: PostgresTicketStore
    memory: ThreadedPostgresSaver  # saved conversations, in Postgres

    def login(self, employee_id: str) -> Identity:
        """Simulated login: the role is looked up, never typed. Raises LoginError."""
        with self.pool.connection() as conn:
            return login(conn, employee_id)

    def check_database(self) -> None:
        check_database(self.pool)

    def search(self, question: str):
        vector = self.embedder.embed_question(question)
        with self.pool.connection() as conn:
            return hybrid_search(conn, question, vector)


def build_models(settings: Settings) -> tuple[ModelPool, object]:
    """The model pools, built first so a missing key is reported before anything starts."""
    try:
        # Each pool takes turns between providers, so every free quota gets used.
        model = build_pool(settings.agent_models, settings)
        # The classifier uses its own models, with no randomness.
        classifier = build_pool(settings.classifier_models, settings, temperature=0)
    except ValueError as error:
        raise SystemExit(f"Model setup: {error}. See .env.example.") from None
    return model, make_input_check(make_classifier(classifier))


@asynccontextmanager
async def open_runtime(settings: Settings) -> AsyncIterator[Runtime]:
    model, input_check = build_models(settings)
    # A pool keeps a few database connections open and lends them out, which is much
    # faster than reconnecting for every search. This is the app's own login: it can
    # search policies and look up roles, nothing more.
    with (
        open_pool(settings.app_database_url, max_size=4) as pool,
        open_pool(settings.tickets_database_url, max_size=2) as ticket_pool,
        open_memory(settings.memory_database_url) as memory,
    ):
        tickets = PostgresTicketStore(ticket_pool.connection)
        yield Runtime(settings, model, input_check, Embedder(), pool, tickets, memory)


@asynccontextmanager
async def open_agent(runtime: Runtime, who: Identity, checkpointer=None):
    """An agent for one logged-in user. Starts that user's employee MCP server, which
    stops when the block ends. Conversations are saved in Postgres unless another
    checkpointer is given."""
    async with open_employee_tools(who, runtime.settings.readonly_database_url) as employee_tools:
        tools = [make_search_tool(runtime.search), *employee_tools, make_ticket_tool(who, runtime.tickets)]
        yield build_agent(
            runtime.model, checkpointer or runtime.memory, tools=tools, user=who, input_check=runtime.input_check
        )


def voice_services(settings: Settings) -> tuple[Transcriber, Speaker]:
    if settings.groq_api_key is None:
        raise SystemExit("Voice needs GROQ_API_KEY in .env. See .env.example.")
    # One quick retry at most; a stuck call should fail rather than hang the user.
    client = Groq(api_key=settings.groq_api_key.get_secret_value(), max_retries=1, timeout=60)
    return Transcriber(client, settings.stt_model), Speaker(client, settings.tts_model, settings.tts_voice)
