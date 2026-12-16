"""The web server: python -m uvicorn app.api.main:real_app --factory"""

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import FastAPI

from app.api.sessions import SessionSigner
from app.employees.access import Identity


@dataclass
class Services:
    """Everything the endpoints need, passed in so tests can hand over fakes."""

    login: Callable[[str], Identity]  # raises LoginError
    open_agent: Callable  # Identity -> async context manager giving an agent
    transcribe: Callable[[bytes, str], str]
    speak: Callable[[str], bytes]
    signer: SessionSigner


def create_app(services: Services | None = None, lifespan=None) -> FastAPI:
    app = FastAPI(title="HR/IT helpdesk", lifespan=lifespan)
    if services is not None:
        app.state.services = services
    return app
