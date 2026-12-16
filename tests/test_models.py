import pytest
from langchain_core.messages import AIMessage

from app.models import ModelPool


class RateLimited(Exception):
    status_code = 429


class FakeModel:
    """Answers with its own name, or raises the error it was given."""

    def __init__(self, name, error=None):
        self.name, self.error, self.calls = name, error, 0

    def invoke(self, messages, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return AIMessage(self.name)

    def bind_tools(self, tools, **kwargs):
        return FakeModel(f"{self.name}+tools", self.error)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def answers(pool, times):
    return [pool.invoke("hi").text for _ in range(times)]


def test_calls_take_turns_so_both_quotas_get_used():
    pool = ModelPool([FakeModel("groq"), FakeModel("gemini")])

    assert answers(pool, 4) == ["groq", "gemini", "groq", "gemini"]


def test_a_rate_limited_model_rests_and_the_other_carries_on():
    clock = FakeClock()
    groq = FakeModel("groq", RateLimited("429 Too Many Requests"))
    pool = ModelPool([groq, FakeModel("gemini")], rest_seconds=600, clock=clock)

    assert answers(pool, 3) == ["gemini", "gemini", "gemini"]
    assert groq.calls == 1  # tried once, then left alone while resting

    groq.error = None
    clock.now = 601  # rest is over
    assert "groq" in answers(pool, 2)


@pytest.mark.parametrize(
    "message",
    ["Error code: 429 - rate_limit_exceeded", "429 RESOURCE_EXHAUSTED. Quota exceeded"],
)
def test_rate_limits_are_recognised_from_either_provider(message):
    groq = FakeModel("groq", Exception(message))
    pool = ModelPool([groq, FakeModel("gemini")])

    answers(pool, 3)

    assert groq.calls == 1


def test_any_other_error_moves_on_without_resting():
    groq = FakeModel("groq", TimeoutError("504 DEADLINE_EXCEEDED"))
    pool = ModelPool([groq, FakeModel("gemini")])

    assert answers(pool, 2) == ["gemini", "gemini"]
    assert groq.calls == 2  # not rested: a timeout may be a one-off


def test_when_every_model_fails_the_last_error_is_raised():
    pool = ModelPool([FakeModel("groq", RateLimited("429")), FakeModel("gemini", TimeoutError("504"))])

    with pytest.raises(TimeoutError):
        pool.invoke("hi")


def test_when_every_model_is_resting_they_are_tried_anyway():
    clock = FakeClock()
    groq, gemini = FakeModel("groq", RateLimited("429")), FakeModel("gemini", RateLimited("429"))
    pool = ModelPool([groq, gemini], clock=clock)
    with pytest.raises(RateLimited):
        pool.invoke("hi")

    gemini.error = None  # quota came back early
    assert pool.invoke("hi").text == "gemini"


def test_tools_are_bound_to_every_model_and_resting_is_shared():
    groq = FakeModel("groq", RateLimited("429"))
    pool = ModelPool([groq, FakeModel("gemini")])
    pool.invoke("hi")  # groq is now resting

    with_tools = pool.bind_tools(["a tool"])

    assert answers(with_tools, 2) == ["gemini+tools", "gemini+tools"]
