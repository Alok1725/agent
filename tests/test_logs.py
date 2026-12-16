import io
import json
import logging

import pytest

from app.logs import JsonFormatter, log_context, log_event


@pytest.fixture
def lines():
    """Collect what a JSON-formatted handler writes, one parsed object per line."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("test.logs")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    yield logger, lambda: [json.loads(line) for line in stream.getvalue().splitlines()]
    logger.removeHandler(handler)


def test_each_event_is_one_json_line_with_named_fields(lines):
    logger, read = lines

    log_event(logger, "turn", outcome="answered", tools=["search_policies"], seconds=2.5)

    [line] = read()
    assert line["event"] == "turn"
    assert line["level"] == "info"
    assert line["logger"] == "test.logs"
    assert (line["outcome"], line["tools"], line["seconds"]) == ("answered", ["search_policies"], 2.5)
    assert line["time"].endswith("Z")  # UTC, so lines from different machines line up


def test_context_fields_are_added_to_every_line_inside_the_block_only(lines):
    logger, read = lines

    with log_context(request_id="r1", employee="E102"):
        log_event(logger, "login")
        log_event(logger, "turn")
    log_event(logger, "after")

    inside, also_inside, after = read()
    assert inside["employee"] == also_inside["employee"] == "E102"
    assert inside["request_id"] == "r1"
    assert "employee" not in after


def test_an_error_is_logged_with_its_type_and_trace(lines):
    logger, read = lines

    try:
        raise TimeoutError("504 DEADLINE_EXCEEDED")
    except TimeoutError:
        logger.exception("agent_failed")

    [line] = read()
    assert line["event"] == "agent_failed"
    assert line["level"] == "error"
    assert "TimeoutError: 504 DEADLINE_EXCEEDED" in line["traceback"]


def test_plain_log_calls_still_work(lines):
    logger, read = lines

    logger.warning("SESSION_SECRET is not set")

    assert read()[0]["event"] == "SESSION_SECRET is not set"
