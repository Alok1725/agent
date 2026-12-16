from app.config import Settings


def test_the_readonly_url_swaps_in_the_readonly_login():
    settings = Settings(
        database_url="postgresql://owner:ownerpw@db.example:5433/helpdesk",
        readonly_password="rp",
    )

    assert settings.readonly_database_url == "postgresql://helpdesk_readonly:rp@db.example:5433/helpdesk"


def test_the_readonly_login_name_can_be_changed():
    settings = Settings(
        database_url="postgresql://owner:ownerpw@db.example:5433/helpdesk",
        readonly_role="someone_else",
        readonly_password="rp",
    )

    assert settings.readonly_database_url.startswith("postgresql://someone_else:rp@")


def test_the_chat_connects_with_its_own_login():
    settings = Settings(
        database_url="postgresql://owner:ownerpw@db.example:5433/helpdesk",
        app_role="the_app",
        app_password="ap",
    )

    assert settings.app_database_url == "postgresql://the_app:ap@db.example:5433/helpdesk"


def test_the_agent_and_the_classifier_each_take_turns_between_two_providers():
    # On free tiers each model has its own daily quota, so four models share the work.
    settings = Settings(_env_file=None)

    assert settings.agent_models == "groq:openai/gpt-oss-120b,google_genai:gemini-3.5-flash"
    assert settings.classifier_models == "groq:openai/gpt-oss-20b,google_genai:gemini-3.5-flash-lite"


def test_voice_uses_groq_whisper_and_orpheus_by_default():
    settings = Settings(_env_file=None)

    assert settings.stt_model == "whisper-large-v3-turbo"
    assert settings.tts_model == "canopylabs/orpheus-v1-english"
    assert settings.tts_voice == "troy"


def test_empty_variables_mean_use_the_default(monkeypatch):
    # Docker Compose passes an unset ${VAR:-} as an empty string.
    monkeypatch.setenv("AGENT_MODELS", "")
    monkeypatch.setenv("SESSION_SECRET", "")
    monkeypatch.setenv("GROQ_API_KEY", "")

    settings = Settings(_env_file=None)

    assert settings.agent_models == "groq:openai/gpt-oss-120b,google_genai:gemini-3.5-flash"
    assert settings.session_secret is None
    assert settings.groq_api_key is None
