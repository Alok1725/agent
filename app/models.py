"""Chat models from more than one provider, used as equal partners.

Calls take turns between the models, so every free quota gets used. A model that hits
its rate limit rests for a while and the others carry on; any other error just moves on
to the next model.
"""

import logging
import threading
import time
from collections.abc import Callable, Sequence

from langchain.chat_models import init_chat_model

logger = logging.getLogger(__name__)


def is_rate_limit(error: Exception) -> bool:
    """Groq raises an error with status_code 429; Gemini says RESOURCE_EXHAUSTED."""
    if getattr(error, "status_code", None) == 429:
        return True
    text = str(error).lower()
    return any(sign in text for sign in ("429", "rate limit", "rate_limit", "resource_exhausted"))


class _PoolState:
    """Whose turn it is and who is resting. Shared with the copy that has tools bound."""

    def __init__(self, size: int, rest_seconds: float, clock: Callable[[], float]):
        self.next = 0
        self.resting_until = [0.0] * size
        self.rest_seconds = rest_seconds
        self.clock = clock
        self.lock = threading.Lock()  # calls may come from several threads


class ModelPool:
    """Looks like one chat model to the agent: it has invoke and bind_tools."""

    def __init__(
        self,
        models: Sequence,
        rest_seconds: float = 600,
        clock: Callable[[], float] = time.monotonic,
        names: Sequence[str] | None = None,
        _state: _PoolState | None = None,
    ):
        self._models = list(models)
        # Names only label the log lines, so we can see which provider is struggling.
        self._names = list(names) if names else [f"model {i + 1}" for i in range(len(self._models))]
        self._state = _state or _PoolState(len(self._models), rest_seconds, clock)

    @property
    def models(self) -> list:
        return list(self._models)

    def bind_tools(self, tools, **kwargs) -> "ModelPool":
        bound = [m.bind_tools(tools, **kwargs) for m in self._models]
        return ModelPool(bound, names=self._names, _state=self._state)

    def invoke(self, messages, **kwargs):
        state, count = self._state, len(self._models)
        with state.lock:
            start, now = state.next, state.clock()
        in_turn = [(start + step) % count for step in range(count)]
        awake = [i for i in in_turn if state.resting_until[i] <= now]

        last_error: Exception | None = None
        # If everyone is resting, try them all anyway: a quota may have come back early.
        for i in awake or in_turn:
            try:
                reply = self._models[i].invoke(messages, **kwargs)
            except Exception as error:
                last_error = error
                resting = is_rate_limit(error)
                if resting:
                    with state.lock:
                        state.resting_until[i] = state.clock() + state.rest_seconds
                logger.warning(
                    "%s failed, %s: %s: %.200s",
                    self._names[i],
                    "resting it" if resting else "trying the next model",
                    type(error).__name__,
                    error,
                )
                continue
            with state.lock:
                state.next = (i + 1) % count  # the other model's turn next
            return reply
        raise last_error


# Which setting holds each provider's key. The env variable is the same name in capitals.
PROVIDER_KEYS = {"groq": "groq_api_key", "openai": "openai_api_key", "google_genai": "gemini_api_key"}


def build_pool(specs: str, settings, temperature: float | None = None) -> ModelPool:
    """Build a pool from "provider:model,provider:model". Fails at startup, naming the
    missing key, rather than halfway through a chat."""
    models, names = [], []
    for spec in filter(None, (part.strip() for part in specs.split(","))):
        provider, _, name = spec.partition(":")
        if provider not in PROVIDER_KEYS or not name:
            raise ValueError(f"Not a provider:model pair this app supports: {spec!r}")
        key = getattr(settings, PROVIDER_KEYS[provider])
        if key is None or not key.get_secret_value():
            raise ValueError(f"{name} needs {PROVIDER_KEYS[provider].upper()} in .env")
        extra = {} if temperature is None else {"temperature": temperature}
        models.append(
            init_chat_model(
                name,
                model_provider=provider,
                api_key=key.get_secret_value(),
                # The clients' own retries wait longer and longer; the pool switches instead.
                max_retries=1,
                timeout=30,
                **extra,
            )
        )
        names.append(spec)
    if not models:
        raise ValueError("No models listed")
    return ModelPool(models, names=names)
