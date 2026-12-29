"""Wyoming event handler for Google STT."""

import asyncio
import contextlib
import logging
import time
from typing import Any

from google.api_core.exceptions import GoogleAPICallError
from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioChunkConverter, AudioStart, AudioStop
from wyoming.error import Error
from wyoming.event import Event
from wyoming.info import Describe, Info
from wyoming.server import AsyncEventHandler

from . import SpeechConfig
from .google_stt import (
    CHANNELS,
    SAMPLE_RATE,
    SAMPLE_WIDTH,
    AudioStream,
    GoogleSpeechTranscriberAsync,
)

_LOGGER = logging.getLogger(__name__)


class GoogleEventHandler(AsyncEventHandler):
    """One connection. Each request gets exactly one answer: a transcript or an error.

    The answer goes out as soon as Google has it, even if the audio has not ended. Home Assistant
    listens while it uploads, so whoever notices first that the command ended wins: Google or the
    voice detection of Home Assistant.
    """

    def __init__(
        self,
        google_stt: GoogleSpeechTranscriberAsync,
        wyoming_info: Info,
        speech_config: SpeechConfig,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._google_stt = google_stt
        self._info_event = wyoming_info.event()
        self._config = speech_config

        self._request = Transcribe()
        self._converter = self._new_converter()
        self._audio: AudioStream | None = None
        self._task: asyncio.Task[None] | None = None
        self._answered = False
        self._audio_ended: float | None = None

    @staticmethod
    def _new_converter() -> AudioChunkConverter:
        return AudioChunkConverter(rate=SAMPLE_RATE, width=SAMPLE_WIDTH, channels=CHANNELS)

    async def handle_event(self, event: Event) -> bool:
        """Handle a single Wyoming event. Returning False ends the connection."""
        if AudioChunk.is_type(event.type):
            # Once Google has the whole command, the rest of the audio is not needed.
            if self._audio is not None and not self._audio.closed:
                chunk = self._converter.convert(AudioChunk.from_event(event))
                # The converter may return a bytearray, which protobuf rejects.
                self._audio.put(bytes(chunk.audio))
        elif Describe.is_type(event.type):
            await self.write_event(self._info_event)
        elif Transcribe.is_type(event.type):
            self._request = Transcribe.from_event(event)
        elif AudioStart.is_type(event.type):
            await self._cancel()
            self._converter = self._new_converter()
            self._answered, self._audio_ended = False, None
            self._audio = AudioStream()
            # The connection with Google opens while the person is still speaking.
            self._task = asyncio.create_task(self._transcribe(self._audio, self._request))
        elif AudioStop.is_type(event.type):
            await self._finish()
            return False
        return True

    async def _transcribe(self, audio: AudioStream, request: Transcribe) -> None:
        """Transcribe and answer, without waiting for the end of the audio."""
        names = request.transcript_names or []
        terms = [*self._config.phrases, *(request.transcript_terms or [])]
        languages = self._config.languages_for(request.language)
        _LOGGER.debug("Languages: %s, names: %d, terms: %d", languages, len(names), len(terms))
        try:
            result = await self._google_stt.transcribe_streaming(
                audio=audio,
                languages=languages,
                model=self._config.model,
                single_utterance=self._config.single_utterance,
                phrase_sets=[
                    (names, self._config.names_boost),
                    (terms, self._config.phrase_boost),
                ],
            )
        except GoogleAPICallError as error:
            _LOGGER.error("Google returned an error: %s", error)
            await self._answer_error(error.message, "google-error")
        except Exception as error:
            _LOGGER.exception("The transcription failed")
            await self._answer_error(type(error).__name__, "stt-error")
        else:
            if self._audio_ended is None:
                when = "before the audio ended"
            else:
                when = f"{1000 * (time.perf_counter() - self._audio_ended):.0f} ms after the audio"
            _LOGGER.info(
                "Transcribed %s (%.1f s of audio, language: %s, %s)",
                when,
                result.audio_seconds,
                result.language or languages[0],
                "with text" if result.text else "nothing was understood",
            )
            _LOGGER.debug("Text: %r", result.text)
            await self._answer(Transcript(text=result.text, language=result.language).event())

    async def _finish(self) -> None:
        """The audio ended: wait for the answer, but not forever."""
        if self._audio is None or self._task is None:
            await self._answer(Transcript(text="").event())
            return
        self._audio_ended = time.perf_counter()
        self._audio.end()
        await asyncio.wait({self._task}, timeout=self._config.timeout)
        if not self._answered:
            await self._cancel()
            _LOGGER.error("Google did not answer within %s seconds", self._config.timeout)
            await self._answer_error("Google did not answer in time", "timeout")

    async def _answer(self, event: Event) -> None:
        self._answered = True
        with contextlib.suppress(ConnectionError):  # nobody is waiting for it any more
            await self.write_event(event)

    async def _answer_error(self, text: str, code: str) -> None:
        """Home Assistant writes it in its log, instead of saying that nobody spoke."""
        await self._answer(Error(text=f"Google STT: {text}", code=code).event())

    async def _cancel(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.wait({self._task})
        self._task = self._audio = None

    async def disconnect(self) -> None:
        """Stop talking to Google when the client leaves."""
        await self._cancel()
