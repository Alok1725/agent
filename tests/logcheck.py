"""Read structured log events from pytest's caplog."""

import json


def events(caplog, name: str) -> list[dict]:
    """The fields of every record logged as this event."""
    return [getattr(r, "fields", {}) for r in caplog.records if r.getMessage() == name]


def everything_logged(caplog) -> str:
    return "\n".join(
        r.getMessage() + " " + json.dumps(getattr(r, "fields", {}), default=str) for r in caplog.records
    )
