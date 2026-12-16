"""One spoken question and its spoken answer."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VoiceReply:
    question: str  # what Whisper heard, shown so the user can spot a mishearing
    answer: str
    audio: bytes


async def voice_turn(agent, config, audio, transcribe, speak, filename="question.webm") -> VoiceReply:
    return VoiceReply("", "", b"")
