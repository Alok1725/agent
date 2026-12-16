"""The web server: python -m uvicorn app.api.main:real_app --factory

Endpoints are async: while one request waits on the model, others are served. The
server keeps no sessions: the signed token says who is asking, and the conversation
history lives in the checkpointer under "employee id / conversation id".
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.api.sessions import InvalidSession, SessionSigner
from app.employees.access import Identity
from app.employees.login import LoginError

logger = logging.getLogger(__name__)

# Same words whatever went wrong, so the reply does not reveal which IDs exist.
LOGIN_FAILED = "Unknown employee ID."
UNAVAILABLE = "The assistant is unavailable right now. Please try again in a minute."


@dataclass
class Services:
    """Everything the endpoints need, passed in so tests can hand over fakes."""

    login: Callable[[str], Identity]  # raises LoginError
    open_agent: Callable  # Identity -> async context manager giving an agent
    transcribe: Callable[[bytes, str], str]
    speak: Callable[[str], bytes]
    signer: SessionSigner


class LoginRequest(BaseModel):
    employee_id: str = Field(max_length=20)


class LoginReply(BaseModel):
    token: str
    employee_id: str
    role: str


class ChatRequest(BaseModel):
    # The input guard refuses anything over 2,000 characters; this only bounds the request.
    message: str = Field(min_length=1, max_length=10_000)


class ChatReply(BaseModel):
    answer: str


@dataclass(frozen=True)
class User:
    who: Identity
    thread_id: str  # namespaced by employee, so one user's history is never another's


def get_services(request: Request) -> Services:
    return request.app.state.services


async def current_user(
    services: Annotated[Services, Depends(get_services)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
) -> User:
    try:
        if credentials is None:
            raise InvalidSession("No token")
        session = services.signer.read(credentials.credentials)
        # The role is looked up on every request: the token only proves who you are.
        who = await asyncio.to_thread(services.login, session.employee_id)
    except (InvalidSession, LoginError):
        raise HTTPException(401, "Please log in again.") from None
    return User(who, f"{who.employee_id}/{session.thread_id}")


async def ask_agent(services: Services, user: User, question: str) -> str:
    config = {"configurable": {"thread_id": user.thread_id}}
    try:
        async with services.open_agent(user.who) as agent:
            result = await agent.ainvoke({"messages": [("user", question)]}, config)
    except Exception:
        logger.exception("agent call failed for %s", user.who.employee_id)
        raise HTTPException(503, UNAVAILABLE) from None
    return result["messages"][-1].text


def create_app(services: Services | None = None, lifespan=None) -> FastAPI:
    app = FastAPI(title="HR/IT helpdesk", lifespan=lifespan)
    if services is not None:
        app.state.services = services

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.post("/api/login")
    async def login(body: LoginRequest, services: Annotated[Services, Depends(get_services)]) -> LoginReply:
        try:
            who = await asyncio.to_thread(services.login, body.employee_id)
        except LoginError:
            raise HTTPException(401, LOGIN_FAILED) from None
        return LoginReply(token=services.signer.issue(who.employee_id), employee_id=who.employee_id, role=who.role)

    @app.post("/api/chat")
    async def chat(
        body: ChatRequest,
        user: Annotated[User, Depends(current_user)],
        services: Annotated[Services, Depends(get_services)],
    ) -> ChatReply:
        return ChatReply(answer=await ask_agent(services, user, body.message))

    return app
