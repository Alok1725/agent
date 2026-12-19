"""docker-compose.yml rules that are easy to lose in an edit."""

from pathlib import Path

import yaml

SERVICES = yaml.safe_load((Path(__file__).parents[1] / "docker-compose.yml").read_text())["services"]


def test_the_database_and_app_come_back_when_docker_restarts():
    # Found 19 Dec: after the PC restarted, the app came back but the database did not.
    assert SERVICES["db"]["restart"] == "unless-stopped"
    assert SERVICES["app"]["restart"] == "unless-stopped"


def test_the_setup_job_runs_once_and_is_not_restarted():
    # It exits when done; restarting it would run setup again and again.
    assert SERVICES["setup"]["restart"] == "no"
