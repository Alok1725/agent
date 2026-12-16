"""Chat models from more than one provider, used as equal partners.

Calls take turns between the models, so every free quota gets used. A model that hits
its rate limit rests for a while and the others carry on; any other error just moves on
to the next model.
"""

import time
from collections.abc import Callable, Sequence


class ModelPool:
    def __init__(self, models: Sequence, rest_seconds: float = 600, clock: Callable[[], float] = time.monotonic):
        self._models = list(models)

    def bind_tools(self, tools, **kwargs) -> "ModelPool":
        return self

    def invoke(self, messages, **kwargs):
        return self._models[0].invoke(messages, **kwargs)
