"""Chat models from more than one provider, used as equal partners.

Calls take turns between the models, so every free quota gets used. A model that hits
its rate limit rests for a while and the others carry on; any other error just moves on
to the next model.
"""

import threading
import time
from collections.abc import Callable, Sequence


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
        _state: _PoolState | None = None,
    ):
        self._models = list(models)
        self._state = _state or _PoolState(len(self._models), rest_seconds, clock)

    def bind_tools(self, tools, **kwargs) -> "ModelPool":
        return ModelPool([m.bind_tools(tools, **kwargs) for m in self._models], _state=self._state)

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
                if is_rate_limit(error):
                    with state.lock:
                        state.resting_until[i] = state.clock() + state.rest_seconds
                continue
            with state.lock:
                state.next = (i + 1) % count  # the other model's turn next
            return reply
        raise last_error


def build_pool(specs: str, settings, temperature: float | None = None) -> ModelPool:
    return ModelPool([])
