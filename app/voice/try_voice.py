"""Try one voice exchange from the terminal, before the web page exists:

    python -m app.voice.try_voice E102 question.wav answer.wav

Logs in, turns the recording into text, runs the same guarded agent as the chat and
saves the spoken answer.
"""

import asyncio
import sys
import time
import uuid
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from app.config import Settings
from app.runtime import open_agent, open_runtime, voice_services
from app.voice.turn import voice_turn


async def main(employee_id: str, question: Path, answer: Path) -> None:
    settings = Settings()
    transcribe, speak = voice_services(settings)
    async with open_runtime(settings) as runtime:
        who = runtime.login(employee_id)
        async with open_agent(runtime, who, InMemorySaver()) as agent:
            config = {"configurable": {"thread_id": str(uuid.uuid4())}}
            started = time.perf_counter()
            reply = await voice_turn(
                agent, config, question.read_bytes(), transcribe, speak, filename=question.name
            )
    print(f"Heard:  {reply.question!r}")
    print(f"Answer: {reply.answer}")
    answer.write_bytes(reply.audio)
    print(f"Saved {len(reply.audio)} bytes to {answer} ({time.perf_counter() - started:.1f} s)")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: python -m app.voice.try_voice EMPLOYEE_ID question.wav answer.wav")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])))
