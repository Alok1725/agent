"""Settings, read from environment variables or the .env file."""

from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # env_ignore_empty: Docker Compose passes an unset ${VAR:-} as "", which must mean
    # "use the default", not "no models" or an empty signing secret.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    # SecretStr hides the value if the settings are ever printed or logged.
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    # Comma-separated provider:model lists. The models in a list take turns (app/models.py).
    # Groq only by default, so one free key runs everything; .env can add Gemini.
    agent_models: str = "groq:openai/gpt-oss-120b"
    classifier_models: str = "groq:openai/gpt-oss-20b"
    # Voice, both on Groq: Whisper turns speech into text, Orpheus reads answers aloud.
    stt_model: str = "whisper-large-v3-turbo"
    tts_model: str = "canopylabs/orpheus-v1-english"
    tts_voice: str = "troy"  # also autumn, diana, hannah, austin, daniel
    # Signs the web login tokens. Unset: a random one, so logins end on restart.
    session_secret: SecretStr | None = None
    # The owner login, for setup and ingest only. The default matches docker-compose.yml.
    database_url: str = "postgresql://helpdesk:helpdesk@127.0.0.1:5433/helpdesk"
    # The login the MCP server uses: it can only read the employee tables.
    readonly_password: str = "readonly"
    readonly_role: str = "helpdesk_readonly"
    # The chat's own login: policy search and login lookup only.
    app_password: str = "app"
    app_role: str = "helpdesk_app"
    # Conversation memory's login: reads and writes saved conversations only.
    memory_password: str = "memory"
    memory_role: str = "helpdesk_memory"
    # Ticket store's login: adds tickets, cannot read them back.
    tickets_password: str = "tickets"
    tickets_role: str = "helpdesk_tickets"

    @property
    def readonly_database_url(self) -> str:
        return self._url_for(self.readonly_role, self.readonly_password)

    @property
    def app_database_url(self) -> str:
        return self._url_for(self.app_role, self.app_password)

    @property
    def memory_database_url(self) -> str:
        return self._url_for(self.memory_role, self.memory_password)

    @property
    def tickets_database_url(self) -> str:
        return self._url_for(self.tickets_role, self.tickets_password)

    def _url_for(self, role: str, password: str) -> str:
        """database_url with its login swapped for another one."""
        parts = urlsplit(self.database_url)
        login = f"{quote(role, safe='')}:{quote(password, safe='')}"
        host = parts.hostname + (f":{parts.port}" if parts.port else "")
        return urlunsplit(parts._replace(netloc=f"{login}@{host}"))
