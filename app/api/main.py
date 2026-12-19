"""The web server: python -m uvicorn app.api.main:real_app --factory

Endpoints are async: while one request waits on the model, others are served. The
server keeps no sessions: the signed token says who is asking, and the conversation
history lives in the checkpointer under "employee id / conversation id".
"""

import asyncio
import base64
import logging
import secrets
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.api.request_log import RequestLog
from app.api.sessions import InvalidSession, SessionSigner
from app.employees.access import Identity
from app.config import Settings
from app.conversation import ask
from app.employees.login import LoginError
from app.logs import log_context, log_event, setup_logging
from app.runtime import open_agent, open_runtime, voice_services
from app.voice.speech import MAX_AUDIO_BYTES
from app.voice.turn import voice_turn

logger = logging.getLogger(__name__)

# Same words whatever went wrong, so the reply does not reveal which IDs exist.
LOGIN_FAILED = "Unknown employee ID."
UNAVAILABLE = "The assistant is unavailable right now. Please try again in a minute."

STATIC = Path(__file__).parent / "static"
# The browser may run only our own script file, and play audio we made in the page.
PAGE_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
}


@dataclass
class Services:
    """Everything the endpoints need, passed in so tests can hand over fakes."""

    login: Callable[[str], Identity]  # raises LoginError
    open_agent: Callable  # Identity -> async context manager giving an agent
    transcribe: Callable[[bytes, str], str]
    speak: Callable[[str], bytes]
    signer: SessionSigner
    check_database: Callable[[], None]  # raises if the database cannot be reached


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


class VoiceReply(BaseModel):
    question: str  # what was heard, so the user can spot a mishearing
    answer: str
    audio_base64: str  # WAV; empty if speech failed, the text still arrives


@dataclass(frozen=True)
class User:
    who: Identity
    thread_id: str  # namespaced by employee, so one user's history is never another's


def get_services(request: Request) -> Services:
    return request.app.state.services


async def current_user(
    request: Request,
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
    request.state.employee = who.employee_id  # for the request's log line
    return User(who, f"{who.employee_id}/{session.thread_id}")


async def with_agent(services: Services, user: User, work, channel: str):
    """Run work(agent, config) with this user's agent; any outage becomes a 503.

    Every line logged inside says who asked and how (chat or voice)."""
    config = {"configurable": {"thread_id": user.thread_id}}
    with log_context(employee=user.who.employee_id, channel=channel):
        try:
            async with services.open_agent(user.who) as agent:
                return await work(agent, config)
        except Exception as error:
            log_event(logger, "agent_failed", logging.ERROR, exc_info=True, error=type(error).__name__)
            raise HTTPException(503, UNAVAILABLE) from None


def create_app(services: Services | None = None, lifespan=None) -> FastAPI:
    app = FastAPI(title="HR/IT helpdesk", lifespan=lifespan)
    if services is not None:
        app.state.services = services

    app.add_middleware(RequestLog)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    async def page() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers=PAGE_HEADERS)

    @app.get("/health")
    async def health(services: Annotated[Services, Depends(get_services)]) -> JSONResponse:
        # Docker's health check. "ok" only if the database answers, so a stopped database
        # shows the app as unhealthy instead of failing every login.
        try:
            await asyncio.to_thread(services.check_database)
        except Exception as error:
            log_event(logger, "health_failed", logging.WARNING, error=type(error).__name__)
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return JSONResponse({"status": "ok"})

    @app.post("/api/login")
    async def login(body: LoginRequest, services: Annotated[Services, Depends(get_services)]) -> LoginReply:
        try:
            who = await asyncio.to_thread(services.login, body.employee_id)
        except LoginError:
            # Not what was typed: it may be someone's name or a password typed in the wrong box.
            log_event(logger, "login_failed", logging.WARNING)
            raise HTTPException(401, LOGIN_FAILED) from None
        log_event(logger, "login", employee=who.employee_id, role=who.role)
        return LoginReply(token=services.signer.issue(who.employee_id), employee_id=who.employee_id, role=who.role)

    @app.post("/api/chat")
    async def chat(
        body: ChatRequest,
        user: Annotated[User, Depends(current_user)],
        services: Annotated[Services, Depends(get_services)],
    ) -> ChatReply:
        async def turn(agent, config):
            return await ask(agent, config, body.message)

        return ChatReply(answer=await with_agent(services, user, turn, channel="chat"))

    @app.post("/api/voice")
    async def voice(
        audio: UploadFile,
        user: Annotated[User, Depends(current_user)],
        services: Annotated[Services, Depends(get_services)],
    ) -> VoiceReply:
        # One byte over the limit is enough for the size check; the rest is never read.
        data = await audio.read(MAX_AUDIO_BYTES + 1)

        def speak_or_skip(text: str) -> bytes:
            try:
                return services.speak(text)
            except Exception as error:
                # The text answer is still sent; only the audio is missing.
                log_event(logger, "speech_failed", logging.WARNING, exc_info=True, error=type(error).__name__)
                return b""

        async def turn(agent, config):
            # Whisper tells the audio format from the file name, e.g. question.webm.
            filename = audio.filename or "question.webm"
            return await voice_turn(agent, config, data, services.transcribe, speak_or_skip, filename)

        reply = await with_agent(services, user, turn, channel="voice")
        return VoiceReply(
            question=reply.question,
            answer=reply.answer,
            audio_base64=base64.b64encode(reply.audio).decode("ascii"),
        )

    return app


def real_app() -> FastAPI:
    """The server with real models, database and voice, opened once at startup."""
    setup_logging()  # JSON lines on stderr, read with: docker compose logs app
    settings = Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        transcribe, speak = voice_services(settings)
        # An empty SESSION_SECRET= counts as unset: an empty key would let anyone sign tokens.
        secret = settings.session_secret.get_secret_value() if settings.session_secret else ""
        if not secret:
            log_event(logger, "session_secret_missing", logging.WARNING,
                      effect="logins end when the server restarts")
            secret = secrets.token_urlsafe(32)
        async with open_runtime(settings) as runtime:
            app.state.services = Services(
                login=runtime.login,
                # Conversations are saved in Postgres, so they survive a restart.
                open_agent=lambda who: open_agent(runtime, who),
                transcribe=transcribe,
                speak=speak,
                signer=SessionSigner(secret),
                check_database=runtime.check_database,
            )
            yield

    return create_app(lifespan=lifespan)
