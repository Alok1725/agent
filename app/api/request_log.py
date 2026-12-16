"""One log line per web request, and an id that ties together every line it causes.

A middleware wraps every request. It picks a random request id, makes it part of the
log context (so the turn, ticket and failure lines inside the request carry it too),
sends it back in the X-Request-ID header, and logs a "request" line at the end.

It is plain ASGI (the interface under FastAPI) rather than FastAPI's @app.middleware:
that one runs the endpoint in a separate task, which would hide what the endpoint
learns, such as who is logged in, from the final line.
"""

import logging
import time
import uuid

from app.logs import log_context, log_event

logger = logging.getLogger(__name__)

QUIET_PATHS = {"/health"}  # polled every 10 seconds; logged only when unhealthy


class RequestLog:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        status = 500  # if the app fails before answering, the server sends a 500

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message.get("headers", []), (b"x-request-id", request_id.encode())]
            await send(message)

        with log_context(request_id=request_id):
            try:
                await self.app(scope, receive, send_with_id)
            finally:
                if scope["path"] not in QUIET_PATHS or status >= 400:
                    # Set by the login check once it knows who is asking.
                    employee = scope.get("state", {}).get("employee")
                    log_event(
                        logger, "request",
                        method=scope["method"], path=scope["path"], status=status,
                        ms=round((time.perf_counter() - started) * 1000, 1),
                        **({"employee": employee} if employee else {}),
                    )
