import pytest
from langchain_core.messages import AIMessage

from app.models import ModelPool
from tests.logcheck import events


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


def test_a_failed_call_is_logged_with_the_model_name_and_reason(caplog):
    groq = FakeModel("groq", TimeoutError("504 DEADLINE_EXCEEDED"))
    pool = ModelPool([groq, FakeModel("gemini")], names=["groq:big", "google_genai:flash"])

    with caplog.at_level("WARNING", logger="app.models"):
        pool.invoke("hi")

    [failure] = events(caplog, "model_failed")
    assert (failure["model"], failure["error"], failure["resting"]) == ("groq:big", "TimeoutError", False)
    assert "504" in failure["detail"]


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


from app.config import Settings  # noqa: E402
from app.models import build_pool  # noqa: E402


def keys(**overrides):
    return Settings(_env_file=None, groq_api_key="gsk_test", gemini_api_key="gem_test", **overrides)


def model_name(model):
    return getattr(model, "model_name", None) or getattr(model, "model", "")


def test_a_pool_is_built_from_provider_model_pairs():
    pool = build_pool("groq:openai/gpt-oss-120b,google_genai:gemini-3.5-flash", keys())

    assert [type(m).__name__ for m in pool.models] == ["ChatGroq", "ChatGoogleGenerativeAI"]
    assert "gpt-oss-120b" in model_name(pool.models[0])
    assert "gemini-3.5-flash" in model_name(pool.models[1])


def test_models_give_up_quickly_so_the_pool_can_switch():
    # The clients' own retries wait longer and longer; one hung for five minutes.
    pool = build_pool("groq:openai/gpt-oss-120b,google_genai:gemini-3.5-flash", keys())

    assert len(pool.models) == 2  # an empty pool would pass the next line trivially
    assert all(m.max_retries <= 1 for m in pool.models)


def test_a_missing_key_is_named_at_startup():
    settings = Settings(_env_file=None, groq_api_key="gsk_test")

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        build_pool("groq:openai/gpt-oss-120b,google_genai:gemini-3.5-flash", settings)


@pytest.mark.parametrize("specs", ["", "gemini-3.5-flash", "mystery:model-x", "groq:"])
def test_a_malformed_list_is_refused(specs):
    with pytest.raises(ValueError):
        build_pool(specs, keys())
