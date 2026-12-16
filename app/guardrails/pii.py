"""Layer 3: hide personal details in the agent's answers.

Presidio has two parts: the analyzer finds personal details, the anonymizer swaps each
one for a label such as <EMAIL_ADDRESS>. We only use its pattern-based checks (with
extras such as phone-number and checksum validation), so no language model is loaded.
Names are not hidden: they say whose record it is, and finding them needs a large model.
"""

from functools import cache

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NoOpNlpEngine
from presidio_analyzer.predefined_recognizers import (
    CreditCardRecognizer,
    IbanRecognizer,
    InAadhaarRecognizer,
    InPanRecognizer,
    PhoneRecognizer,
)
from presidio_anonymizer import AnonymizerEngine

# Presidio's own email check insists on a real internet ending (.com, .in, ...), which
# misses our sample data's reserved .example domain. This pattern accepts any ending.
EMAIL = PatternRecognizer(
    supported_entity="EMAIL_ADDRESS",
    patterns=[Pattern("email", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b", 0.9)],
)

# Each finding comes with a confidence score. Weak guesses (an asset tag that merely
# looks like a PAN scores 0.01) are ignored; a real phone number scores 0.4.
MIN_SCORE = 0.35


@cache  # building the engines takes about a second, so do it once
def _engines() -> tuple[AnalyzerEngine, AnonymizerEngine]:
    registry = RecognizerRegistry(supported_languages=["en"])
    for recognizer in (
        EMAIL,
        PhoneRecognizer(supported_regions=("IN", "US", "GB")),
        CreditCardRecognizer(),  # checks the card checksum
        IbanRecognizer(),  # checks the bank checksum
        InPanRecognizer(),
        InAadhaarRecognizer(),  # checks the Aadhaar checksum
    ):
        registry.add_recognizer(recognizer)
    analyzer = AnalyzerEngine(
        registry=registry,
        nlp_engine=NoOpNlpEngine(models=[{"lang_code": "en", "model_name": "none"}]),
        supported_languages=["en"],
        default_score_threshold=MIN_SCORE,
    )
    return analyzer, AnonymizerEngine()


def redact(text: str) -> str:
    analyzer, anonymizer = _engines()
    findings = analyzer.analyze(text=text, language="en")
    return anonymizer.anonymize(text=text, analyzer_results=findings).text
