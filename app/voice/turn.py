"""One spoken question and its spoken answer.

The transcript goes into the same agent as typed text, so the same guardrails apply:
input checks before the model, and the PII guard before anything is spoken.
"""

import asyncio
from dataclasses import dataclass

from app.voice.speech import VoiceError


@dataclass(frozen=True)
class VoiceReply:
    question: str  # what Whisper heard, shown so the user can spot a mishearing
    answer: str
    audio: bytes


async def voice_turn(agent, config, audio, transcribe, speak, filename="question.webm") -> VoiceReply:
    # The speech calls block while they wait on the network; threads keep the app responsive.
    try:
        question = await asyncio.to_thread(transcribe, audio, filename)
    except VoiceError as problem:
        answer = str(problem)
        return VoiceReply("", answer, await asyncio.to_thread(speak, answer))
    result = await agent.ainvoke({"messages": [("user", question)]}, config)
    answer = result["messages"][-1].text
    return VoiceReply(question, answer, await asyncio.to_thread(speak, answer))
