from app.config import Settings


def test_the_readonly_url_swaps_in_the_readonly_login():
    settings = Settings(
        database_url="postgresql://owner:ownerpw@db.example:5433/helpdesk",
        readonly_password="rp",
    )

    assert settings.readonly_database_url == "postgresql://helpdesk_readonly:rp@db.example:5433/helpdesk"
