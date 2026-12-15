"""Settings, read from environment variables or the .env file."""

from typing import Literal
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    model_provider: Literal["groq", "openai"] = "groq"
    model_name: str = "openai/gpt-oss-20b"
    # SecretStr hides the value if the settings are ever printed or logged.
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    # The default matches docker-compose.yml.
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
        parts = urlsplit(self.database_url)
        login = f"{quote(self.readonly_role, safe='')}:{quote(self.readonly_password, safe='')}"
        host = parts.hostname + (f":{parts.port}" if parts.port else "")
        return urlunsplit(parts._replace(netloc=f"{login}@{host}"))

    @property
    def app_database_url(self) -> str:
        return ""
