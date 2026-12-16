"""Settings, read from environment variables or the .env file."""

from typing import Literal
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    model_provider: Literal["groq", "openai"] = "groq"
    # Separate models: on Groq's free tier each has its own 100-requests-a-day quota.
    model_name: str = "openai/gpt-oss-120b"
    classifier_model_name: str = "openai/gpt-oss-20b"
    # SecretStr hides the value if the settings are ever printed or logged.
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    # Comma-separated provider:model lists. The models in a list take turns (app/models.py).
    agent_models: str = "groq:openai/gpt-oss-120b,google_genai:gemini-3.5-flash"
    classifier_models: str = "groq:openai/gpt-oss-20b,google_genai:gemini-3.5-flash-lite"
    # The owner login, for setup and ingest only. The default matches docker-compose.yml.
    database_url: str = "postgresql://helpdesk:helpdesk@127.0.0.1:5433/helpdesk"
    # The login the MCP server uses: it can only read the employee tables.
    readonly_password: str = "readonly"
    readonly_role: str = "helpdesk_readonly"
    # The chat's own login: policy search and login lookup only.
    app_password: str = "app"
    app_role: str = "helpdesk_app"

    @property
    def api_key(self) -> SecretStr | None:
        return self.groq_api_key if self.model_provider == "groq" else self.openai_api_key

    @property
    def readonly_database_url(self) -> str:
        return self._url_for(self.readonly_role, self.readonly_password)

    @property
    def app_database_url(self) -> str:
        return self._url_for(self.app_role, self.app_password)

    def _url_for(self, role: str, password: str) -> str:
        """database_url with its login swapped for another one."""
        parts = urlsplit(self.database_url)
        login = f"{quote(role, safe='')}:{quote(password, safe='')}"
        host = parts.hostname + (f":{parts.port}" if parts.port else "")
        return urlunsplit(parts._replace(netloc=f"{login}@{host}"))
