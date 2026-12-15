"""Edge TTS narration with the real start and end time of every word."""

import asyncio
import time
from dataclasses import dataclass
from pathlib import Path

import edge_tts
from aiohttp import ClientError
from edge_tts.exceptions import EdgeTTSException

from app.modules.costs.ledger import CallStatus, log_call
from app.shared.errors import StepFailed

TICKS_PER_SECOND = 10_000_000
ATTEMPTS = 3


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


def speak(text: str, voice: str, pace: int, out: Path) -> list[Word]:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            words = asyncio.run(_speak(text, voice, pace, out))
            log_call("voice", voice, 0, 0, 0, 0, CallStatus.OK, provider="edge-tts")
            return words
        except (EdgeTTSException, ClientError, TimeoutError) as e:
            if attempt == ATTEMPTS:
                raise StepFailed(f"Edge TTS failed {ATTEMPTS} times: {e}") from e
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


async def _speak(text: str, voice: str, pace: int, out: Path) -> list[Word]:
    words: list[Word] = []
    with out.open("wb") as audio:
        async for chunk in edge_tts.Communicate(text, voice, rate=f"{pace:+d}%", boundary="WordBoundary").stream():
            if chunk["type"] == "audio":
                audio.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / TICKS_PER_SECOND
                words.append(Word(chunk["text"], start, start + chunk["duration"] / TICKS_PER_SECOND))
    return words
