"""A Google Speech-to-Text that does not exist, speaking the real gRPC protocol."""

import asyncio
import contextlib
import json
import subprocess
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import grpc
from google.cloud import speech_v1
from google.cloud.speech_v1.services.speech.transports import SpeechGrpcAsyncIOTransport

from wyoming_google_stt.google_stt import GoogleSpeechTranscriberAsync

Response = speech_v1.StreamingRecognizeResponse


class FakeGoogle:
    """Hears `speech_seconds` of audio, notices the end and answers after the half-close."""

    def __init__(self, text: str = "enciende la luz") -> None:
        self.text = text
        self.speech_seconds: float | None = None  # None: it only knows when the audio ends
        self.accepts_single_utterance = True
        self.failures: list[grpc.StatusCode] = []  # one for each of the next requests
        self.silent = False
        self.configs: list[Any] = []
        self.audio: list[bytes] = []
        self.half_close_seconds: float | None = None
        self.port = 0

    async def start(self) -> None:
        self._server = grpc.aio.server()
        method = grpc.stream_stream_rpc_method_handler(
            self._recognize,
            request_deserializer=speech_v1.StreamingRecognizeRequest.deserialize,
            response_serializer=Response.serialize,
        )
        self._server.add_generic_rpc_handlers(
            (
                grpc.method_handlers_generic_handler(
                    "google.cloud.speech.v1.Speech", {"StreamingRecognize": method}
                ),
            )
        )
        self.port = self._server.add_insecure_port("127.0.0.1:0")
        await self._server.start()

    async def stop(self) -> None:
        await self._server.stop(0)

    def transcriber(self) -> GoogleSpeechTranscriberAsync:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{self.port}")
        transport = SpeechGrpcAsyncIOTransport(channel=channel)
        return GoogleSpeechTranscriberAsync(speech_v1.SpeechAsyncClient(transport=transport))

    async def _recognize(self, requests: Any, context: Any) -> AsyncIterator[Any]:
        stream = aiter(requests)
        config = (await anext(stream)).streaming_config
        self.configs.append(config)
        self.audio.append(b"")
        if self.failures:
            await context.abort(self.failures.pop(0), "it failed on purpose")
        if config.single_utterance and not self.accepts_single_utterance:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "single_utterance not supported")
        if self.silent:
            await asyncio.sleep(60)

        limit = self.speech_seconds if config.single_utterance else None
        async for request in stream:
            self.audio[-1] += request.audio_content
            if limit is not None and len(self.audio[-1]) >= limit * 32000:
                yield Response(speech_event_type=Response.SpeechEventType.END_OF_SINGLE_UTTERANCE)
                start = time.perf_counter()
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(2):
                        async for _ in stream:
                            pass
                self.half_close_seconds = time.perf_counter() - start
                break
        if self.text:
            alternative = speech_v1.SpeechRecognitionAlternative(transcript=self.text)
            result = speech_v1.StreamingRecognitionResult(
                is_final=True, alternatives=[alternative], language_code="es-us"
            )
            yield Response(results=[result])


def write_key(path: Path) -> Path:
    """Write a key with the right shape that opens nothing."""
    private = subprocess.run(
        ["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    key = {
        "type": "service_account",
        "project_id": "invented",
        "private_key_id": "0",
        "private_key": private,
        "client_email": "stt@invented.iam.gserviceaccount.com",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    path.write_text(json.dumps(key))
    path.chmod(0o600)
    return path
