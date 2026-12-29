"""Asynchronous client for Google Cloud Speech-to-Text (V1, streaming)."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

from google.api_core.exceptions import (
    InternalServerError,
    InvalidArgument,
    ServiceUnavailable,
)
from google.cloud import speech_v1

from . import resolve_language

_LOGGER = logging.getLogger(__name__)

SAMPLE_RATE = 16000
SAMPLE_WIDTH = 2
CHANNELS = 1

# https://docs.cloud.google.com/speech-to-text/quotas
MAX_PHRASES = 5000
MAX_PHRASE_LENGTH = 100
MAX_PHRASES_LENGTH = 100_000
MAX_CHUNK_BYTES = 15_360

_END_OF_SINGLE_UTTERANCE = (
    speech_v1.StreamingRecognizeResponse.SpeechEventType.END_OF_SINGLE_UTTERANCE
)

# If Google rejects a request while audio is being sent, gRPC gives this error and loses the reason.
_REASON_LOST = "Internal error from Core"
_REJECTION_SECONDS = 0.3

# (phrases, boost) pairs; each becomes one SpeechContext.
type PhraseSets = Sequence[tuple[Sequence[str], float]]


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    """Result of a streaming transcription."""

    text: str
    language: str | None
    audio_seconds: float


class AudioStream:
    """The audio of one transcription, fed by the Wyoming handler.

    It keeps every chunk, so another attempt can start again from the beginning.
    """

    def __init__(self) -> None:
        self._chunks: list[bytes] = []
        self._ended = False
        self._closed = False
        self._changed = asyncio.Event()

    @property
    def closed(self) -> bool:
        """True if no more audio will be uploaded."""
        return self._closed

    def put(self, audio: bytes) -> None:
        """Add audio (16 kHz, 16 bit, mono). After the end it is ignored."""
        if self._ended or self._closed:
            return
        for start in range(0, len(audio), MAX_CHUNK_BYTES):
            self._chunks.append(audio[start : start + MAX_CHUNK_BYTES])
        self._changed.set()

    def end(self) -> None:
        """Say that there is no more audio."""
        self._ended = True
        self._changed.set()

    def close(self) -> None:
        """Stop uploading right now, even what is still waiting."""
        self._closed = True
        self._changed.set()

    async def chunks(self) -> AsyncIterator[bytes]:
        """Yield the audio from the beginning until end() or close().

        close() has to wake this up at once: when it returns, the upload is half-closed, as Google
        asks for after the end of the command.
        """
        position = 0
        while not self._closed:
            if position < len(self._chunks):
                position += 1
                yield self._chunks[position - 1]
            elif self._ended:
                return
            else:
                self._changed.clear()
                await self._changed.wait()


def build_speech_contexts(phrase_sets: PhraseSets) -> list[speech_v1.SpeechContext]:
    """Build SpeechContexts, removing duplicates and respecting API limits."""
    contexts: list[speech_v1.SpeechContext] = []
    seen: set[str] = set()
    length = 0
    for phrases, boost in phrase_sets:
        valid: list[str] = []
        for item in phrases:
            phrase = item.strip()
            key = phrase.lower()
            if not phrase or len(phrase) > MAX_PHRASE_LENGTH or key in seen:
                continue
            if len(seen) >= MAX_PHRASES or length + len(phrase) > MAX_PHRASES_LENGTH:
                break
            seen.add(key)
            length += len(phrase)
            valid.append(phrase)
        if valid:
            context = speech_v1.SpeechContext(phrases=valid)
            if boost > 0:
                context.boost = boost
            contexts.append(context)
    return contexts


class GoogleSpeechTranscriberAsync:
    """Transcribes audio while it arrives."""

    def __init__(self, client: speech_v1.SpeechAsyncClient) -> None:
        self._client = client
        # Models that rejected single_utterance; they are not asked again.
        self._without_single_utterance: set[str] = set()

    @classmethod
    def from_file(cls, credentials_file: str) -> GoogleSpeechTranscriberAsync:
        """Use the JSON key of a service account. Needs a running event loop."""
        return cls(speech_v1.SpeechAsyncClient.from_service_account_file(credentials_file))

    async def transcribe_streaming(
        self,
        audio: AudioStream,
        languages: Sequence[str],
        model: str,
        single_utterance: bool = True,
        phrase_sets: PhraseSets = (),
    ) -> TranscriptionResult:
        """Return the final text as soon as Google has it.

        `languages` is the primary one followed by up to 3 alternatives. With `single_utterance`,
        Google decides where the command ends, and the audio may still be arriving by then.

        It tries again, with the audio kept so far, if the model does not accept
        `single_utterance`, if the connection had been lost while nobody was speaking or if gRPC
        lost the reason of a rejection. Each one, only once.
        """
        speech_contexts = build_speech_contexts(phrase_sets)
        single = single_utterance and model not in self._without_single_utterance
        gave_up_single = reconnected = careful = False
        while True:
            try:
                result = await self._recognize(
                    audio, languages, model, single, speech_contexts, careful
                )
            except InvalidArgument as error:
                if not single or audio.closed:
                    raise
                single, gave_up_single = False, True
                _LOGGER.warning(
                    "Google rejected the request (%s); trying without single_utterance",
                    error.message,
                )
            except ServiceUnavailable as error:
                if reconnected or audio.closed:
                    raise
                reconnected = True
                _LOGGER.warning("The connection with Google was lost (%s); retrying", error.message)
            except InternalServerError as error:
                if careful or audio.closed or _REASON_LOST not in error.message:
                    raise
                careful = True
                _LOGGER.debug("Google rejected the request; asking again to know why")
            else:
                if gave_up_single:  # only now it is known that this was the problem
                    self._without_single_utterance.add(model)
                return result

    async def _recognize(
        self,
        audio: AudioStream,
        languages: Sequence[str],
        model: str,
        single_utterance: bool,
        speech_contexts: list[speech_v1.SpeechContext],
        careful: bool,
    ) -> TranscriptionResult:
        """Run one StreamingRecognize call. If `careful`, let Google reject it before the audio."""
        streaming_config = speech_v1.StreamingRecognitionConfig(
            config=speech_v1.RecognitionConfig(
                encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=SAMPLE_RATE,
                audio_channel_count=CHANNELS,
                language_code=languages[0],
                alternative_language_codes=list(languages[1:]),
                model=model,
                speech_contexts=speech_contexts,
            ),
            # Home Assistant 2026.12 ignores partial results from Wyoming.
            interim_results=False,
            single_utterance=single_utterance,
        )
        bytes_sent = 0

        async def requests() -> AsyncIterator[speech_v1.StreamingRecognizeRequest]:
            nonlocal bytes_sent
            yield speech_v1.StreamingRecognizeRequest(streaming_config=streaming_config)
            if careful:
                await asyncio.sleep(_REJECTION_SECONDS)
            async for chunk in audio.chunks():
                bytes_sent += len(chunk)
                yield speech_v1.StreamingRecognizeRequest(audio_content=chunk)

        parts: list[str] = []
        language: str | None = None
        responses = await self._client.streaming_recognize(requests=requests())
        try:
            async for response in responses:
                if response.speech_event_type == _END_OF_SINGLE_UTTERANCE:
                    _LOGGER.debug("Google detected the end of the command")
                    audio.close()
                for result in response.results:
                    if not (result.is_final and result.alternatives):
                        continue
                    parts.append(result.alternatives[0].transcript.strip())
                    if result.language_code:
                        language = resolve_language(result.language_code, languages)
                if single_utterance and parts:
                    break
        finally:
            with contextlib.suppress(Exception):
                responses.cancel()

        audio.close()
        return TranscriptionResult(
            text=" ".join(part for part in parts if part),
            language=language,
            audio_seconds=bytes_sent / (SAMPLE_RATE * SAMPLE_WIDTH * CHANNELS),
        )
