"""The real server between a Wyoming client that behaves like Home Assistant and a fake Google."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from typing import Any

import grpc
import pytest
from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.error import Error
from wyoming.event import Event
from wyoming.info import Describe, Info
from wyoming.server import AsyncTcpServer

from fakes.google import FakeGoogle
from wyoming_google_stt import SpeechConfig
from wyoming_google_stt.__main__ import build_info
from wyoming_google_stt.checks import is_healthy
from wyoming_google_stt.handler import GoogleEventHandler

CHUNK = AudioChunk(16000, 2, 1, b"\x01\x02" * 512)  # 32 ms, like the ones of Home Assistant


@pytest.fixture
async def google() -> AsyncIterator[FakeGoogle]:
    fake = FakeGoogle()
    await fake.start()
    yield fake
    await fake.stop()


@asynccontextmanager
async def serving(google: FakeGoogle, **options: Any) -> AsyncIterator[int]:
    config = SpeechConfig(language="es-US", **options)
    server = AsyncTcpServer("127.0.0.1", 0)
    handler = partial(GoogleEventHandler, google.transcriber(), build_info(config.model), config)
    await server.start(handler)
    assert server._server is not None
    try:
        yield server._server.sockets[0].getsockname()[1]  # type: ignore[attr-defined]
    finally:
        await server.stop()


async def begin(client: AsyncTcpClient, **request: Any) -> None:
    await client.write_event(Transcribe(**request).event())
    await client.write_event(AudioStart(16000, 2, 1).event())


async def answer(client: AsyncTcpClient) -> Event:
    async with asyncio.timeout(5):
        event = await client.read_event()
    assert event is not None
    return event


async def say(port: int, chunks: int = 10, **request: Any) -> Event:
    async with AsyncTcpClient("127.0.0.1", port) as client:
        await begin(client, **request)
        for _ in range(chunks):
            await client.write_event(CHUNK.event())
        await client.write_event(AudioStop().event())
        event = await answer(client)
        assert await client.read_event() is None  # one answer, and the connection ends
        return event


async def test_transcript(google: FakeGoogle) -> None:
    async with serving(google) as port:
        event = await say(port, language="es")
    assert Transcript.from_event(event) == Transcript("enciende la luz", language="es-US")
    assert google.audio == [CHUNK.audio * 10]
    assert google.configs[0].config.language_code == "es-US"


async def test_the_answer_does_not_wait_for_the_end_of_the_audio(google: FakeGoogle) -> None:
    """This is what saves time with Home Assistant 2026.12, which listens while it uploads."""
    google.speech_seconds = 0.3
    async with serving(google) as port, AsyncTcpClient("127.0.0.1", port) as client:
        await begin(client, language="es")
        for _ in range(10):  # 0.32 s, and then nothing: neither audio nor AudioStop
            await client.write_event(CHUNK.event())
        start = time.perf_counter()
        event = await answer(client)
        assert time.perf_counter() - start < 1
        assert Transcript.from_event(event).text == "enciende la luz"
        assert google.half_close_seconds is not None
        assert google.half_close_seconds < 0.5

        # What was still on its way does not cause another answer.
        await client.write_event(CHUNK.event())
        await client.write_event(AudioStop().event())
        assert await client.read_event() is None
    assert len(google.configs) == 1


async def test_a_model_without_single_utterance(google: FakeGoogle) -> None:
    google.accepts_single_utterance = False
    async with serving(google) as port:
        assert Transcript.is_type((await say(port)).type)
        assert Transcript.is_type((await say(port)).type)
    asked = [config.single_utterance for config in google.configs]
    assert asked[0]
    assert asked[-2:] == [False, False]  # the second sentence already knows it
    assert google.audio[-2:] == [CHUNK.audio * 10] * 2  # nothing is lost in the second attempt


async def test_a_lost_connection_is_tried_again_once(google: FakeGoogle) -> None:
    google.failures = [grpc.StatusCode.UNAVAILABLE]
    async with serving(google) as port:
        assert Transcript.is_type((await say(port)).type)
        assert google.audio[-1] == CHUNK.audio * 10
        google.failures = [grpc.StatusCode.UNAVAILABLE] * 3  # gRPC may hide one of them
        assert Error.is_type((await say(port)).type)


async def test_a_problem_is_not_disguised_as_silence(google: FakeGoogle) -> None:
    google.failures = [grpc.StatusCode.PERMISSION_DENIED] * 2  # gRPC may hide the first one
    async with serving(google) as port:
        error = Error.from_event(await say(port))
    assert error.code == "google-error"
    assert "it failed on purpose" in error.text  # the reason of Google, not the one of gRPC


async def test_silence(google: FakeGoogle) -> None:
    google.text = ""
    async with serving(google) as port:
        assert Transcript.from_event(await say(port)).text == ""


async def test_google_does_not_answer(google: FakeGoogle) -> None:
    google.silent = True
    async with serving(google, timeout=0.2) as port:
        assert Error.from_event(await say(port)).code == "timeout"


async def test_names_have_their_own_weight(google: FakeGoogle) -> None:
    async with serving(google) as port:
        await say(
            port,
            transcript_names=["Velador", "velador "],
            transcript_terms=["modo cine", "velador", "living"],
        )
    contexts = google.configs[0].config.speech_contexts
    assert [(list(c.phrases), c.boost) for c in contexts] == [
        (["Velador"], 15),
        (["modo cine", "living"], 10),
    ]


async def test_what_home_assistant_reads(google: FakeGoogle) -> None:
    async with serving(google) as port:
        async with AsyncTcpClient("127.0.0.1", port) as client:
            await client.write_event(Describe().event())
            program = Info.from_event(await answer(client)).asr[0]
        assert await is_healthy(f"tcp://0.0.0.0:{port}")
    assert program.requires_external_vad
    assert not program.prefers_auto_gain_enabled
    assert not program.prefers_noise_reduction_enabled
    assert "es-US" in program.models[0].languages
    assert not await is_healthy(f"tcp://127.0.0.1:{port}")
