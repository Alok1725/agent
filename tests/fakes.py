"""Scripted stand-ins for a chat model, so tests need no API key and no network."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from pydantic import Field


class ToolCallingFakeModel(GenericFakeChatModel):
    """A scripted model that accepts tools, like a real chat model does."""

    def bind_tools(self, tools, **kwargs):
        return self


class RecordingFakeModel(ToolCallingFakeModel):
    """Also keeps every list of messages it was sent."""

    seen: list = Field(default_factory=list)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(messages)
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class FailingFakeModel(GenericFakeChatModel):
    """Raises on every call, like a model whose API is down."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise ConnectionError("model API unavailable")
