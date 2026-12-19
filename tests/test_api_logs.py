"""The web server's log lines, read back exactly as they are written: one JSON object each."""

import io
import json
import logging
from pathlib import Path

import pytest

from app.logs import JsonFormatter
from tests.fakes import FailingFakeModel
from tests.test_api import answers, database_down, log_in, make_client


@pytest.fixture
def lines():
    """The JSON lines logged during the test, as dicts."""
    out = io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    old_level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    yield lambda event=None: [
        line for line in map(json.loads, out.getvalue().splitlines()) if event in (None, line["event"])
    ]
    root.removeHandler(handler)
    root.setLevel(old_level)


def test_each_request_is_logged_once_with_an_id_it_also_returns(lines):
    response = make_client(answers()).post("/api/login", json={"employee_id": "E102"})

    [request] = lines("request")
    assert (request["method"], request["path"], request["status"]) == ("POST", "/api/login", 200)
    assert isinstance(request["ms"], float)
    assert request["request_id"] == response.headers["X-Request-ID"]


def test_every_request_gets_its_own_id(lines):
    client = make_client(answers())

    first = client.post("/api/login", json={"employee_id": "E102"}).headers["X-Request-ID"]
    second = client.post("/api/login", json={"employee_id": "E102"}).headers["X-Request-ID"]

    assert first != second


def test_lines_logged_during_a_chat_say_which_request_employee_and_channel(lines):
    client = make_client(answers("You get 12 sick days."))
    me = log_in(client, "E102")

    response = client.post("/api/chat", json={"message": "How many sick days?"}, headers=me)

    [turn] = lines("turn")
    assert turn["request_id"] == response.headers["X-Request-ID"]
    assert (turn["employee"], turn["channel"]) == ("E102", "chat")
    assert lines("request")[-1]["employee"] == "E102"


def test_logins_are_logged_and_a_failed_one_does_not_record_what_was_typed(lines):
    client = make_client(answers())

    client.post("/api/login", json={"employee_id": "E101"})
    client.post("/api/login", json={"employee_id": "E199"})

    assert [(l["employee"], l["role"]) for l in lines("login")] == [("E101", "hr")]
    assert len(lines("login_failed")) == 1
    assert "E199" not in json.dumps(lines())


def test_an_agent_failure_is_logged_with_who_and_what_went_wrong(lines):
    client = make_client(FailingFakeModel(messages=iter([])))
    me = log_in(client, "E102")

    client.post("/api/chat", json={"message": "How many sick days?"}, headers=me)

    [failure] = lines("agent_failed")
    assert (failure["level"], failure["employee"], failure["error"]) == ("error", "E102", "ConnectionError")
    assert "Traceback" in failure["traceback"]
    assert "sick days" not in json.dumps(lines())


def test_healthy_health_checks_are_not_logged(lines):
    # Docker asks every 10 seconds; logging each would bury everything else.
    make_client(answers()).get("/health")

    assert lines("request") == []


def test_an_unhealthy_health_check_is_logged_with_the_reason(lines):
    make_client(answers(), check_database=database_down).get("/health")

    assert [l["status"] for l in lines("request")] == [503]
    [failure] = lines("health_failed")
    assert (failure["level"], failure["error"]) == ("warning", "ConnectionError")


def test_the_container_leaves_request_lines_to_the_app():
    # Uvicorn's own access log would print a second, plain-text line per request.
    assert "--no-access-log" in (Path(__file__).parents[1] / "Dockerfile").read_text()
