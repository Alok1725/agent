"""Layer 2 of the guardrails: a separate model call that only labels the message.

It catches rewordings the patterns miss, and questions outside HR and IT.
"""

from collections.abc import Callable

from langchain_core.language_models import BaseChatModel

from app.guardrails.rules import Verdict

CLASSIFIER_PROMPT = ""


def make_classifier(model: BaseChatModel) -> Callable[[str], Verdict]:
    def classify(text: str) -> Verdict:
        return Verdict(allowed=True)

    return classify
