"""The integration of the real Home Assistant understands this server, and gains time with it."""

import asyncio
import json
import os
import subprocess
from functools import partial
from pathlib import Path

import grpc
import pytest
from wyoming.server import AsyncTcpServer

from fakes.google import FakeGoogle
from wyoming_google_stt import SpeechConfig
from wyoming_google_stt.__main__ import build_info
from wyoming_google_stt.handler import GoogleEventHandler

pytestmark = pytest.mark.contract
IMAGE = os.environ.get("HASS_IMAGE", "ghcr.io/home-assistant/home-assistant:2026.12")
SCRIPT = Path(__file__).with_name("inside_home_assistant.py")


def ask(port: int) -> dict[str, object]:
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--add-host=host.docker.internal:host-gateway",
            f"--volume={SCRIPT}:/test.py:ro",
            "--workdir=/usr/src/homeassistant",
            "--entrypoint=python3",
            IMAGE,
            "/test.py",
            "host.docker.internal",
            str(port),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    answer: dict[str, object] = json.loads(result.stdout.splitlines()[-1])
    return answer


async def test_home_assistant() -> None:
    google = FakeGoogle()
    google.speech_seconds = 1
    await google.start()
    config = SpeechConfig(language="es-US")
    server = AsyncTcpServer("0.0.0.0", 0)
    await server.start(
        partial(GoogleEventHandler, google.transcriber(), build_info(config.model), config)
    )
    port = server._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
    try:
        answer = await asyncio.to_thread(ask, port)
        assert answer["platforms"] == ["stt"]
        assert answer["accepted"]
        assert answer["raw_audio"]
        assert (answer["text"], answer["result"]) == ("enciende la luz", "success")
        # The microphone was going to be open for 5 seconds.
        assert float(str(answer["seconds"])) < 2.5

        google.failures = [grpc.StatusCode.PERMISSION_DENIED] * 2
        assert (await asyncio.to_thread(ask, port))["result"] == "error"
    finally:
        await server.stop()
        await google.stop()
