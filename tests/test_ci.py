import pytest

from tests.conftest import missing_database


def outcome_of_missing_database():
    # Caught by hand: a skip that escaped the test would mark this test skipped,
    # hiding exactly the problem it is meant to catch.
    try:
        missing_database()
    except BaseException as outcome:  # pytest's skip and fail are BaseExceptions
        return type(outcome)
    return None


def test_without_postgres_database_tests_are_skipped_locally(monkeypatch):
    monkeypatch.delenv("CI", raising=False)

    assert outcome_of_missing_database() is pytest.skip.Exception


def test_in_ci_a_missing_database_fails_instead_of_skipping(monkeypatch):
    # GitHub Actions sets CI=true. A skipped database test there would hide a broken setup.
    monkeypatch.setenv("CI", "true")

    assert outcome_of_missing_database() is pytest.fail.Exception
