import io
import json
import logging

import pytest

from app.logs import JsonFormatter, log_context, log_event, setup_logging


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


TOUCHED = ["", "uvicorn", "uvicorn.error", "uvicorn.access", "httpx", "httpx2", "httpcore", "mcp",
           "presidio-analyzer", "langchain_google_genai"]


@pytest.fixture
def stderr_lines(capsys):
    """Run the real setup, then put the global logging state back as it was."""
    saved = {name: (logging.getLogger(name).handlers[:], logging.getLogger(name).level,
                    logging.getLogger(name).propagate) for name in TOUCHED}
    yield lambda: [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    for name, (handlers, level, propagate) in saved.items():
        logger = logging.getLogger(name)
        logger.handlers, logger.level, logger.propagate = handlers, level, propagate


def test_the_server_messages_come_out_as_json_but_its_access_lines_do_not(stderr_lines):
    # What uvicorn does with --no-access-log, before our app starts.
    logging.getLogger("uvicorn.access").propagate = False

    setup_logging()
    logging.getLogger("uvicorn.error").info("Application startup complete.")
    logging.getLogger("uvicorn.access").info('127.0.0.1 - "POST /api/chat" 200')

    # Our own "request" line replaces the access line; one line per request is enough.
    assert [line["event"] for line in stderr_lines()] == ["Application startup complete."]


def test_library_chatter_is_hidden_and_their_problems_are_not(stderr_lines):
    setup_logging()
    logging.getLogger("presidio-analyzer").info("Loaded recognizer: PhoneRecognizer")
    logging.getLogger("httpx2").info("HTTP Request: POST https://example.invalid/v1 200")
    # Expected on every Gemini call after a Groq one: the two models take turns.
    logging.getLogger("langchain_google_genai").warning("Dropping reasoning block from provider 'groq'")
    logging.getLogger("httpx2").warning("connection pool full")

    assert [line["event"] for line in stderr_lines()] == ["connection pool full"]
