"""Is everything in place: the key, Google, and the server itself."""

import asyncio
from urllib.parse import urlsplit

from google.api_core.exceptions import (
    Forbidden,
    GoogleAPICallError,
    InvalidArgument,
    ServiceUnavailable,
    Unauthorized,
)
from google.auth.exceptions import GoogleAuthError
from google.oauth2 import service_account
from wyoming.client import AsyncClient
from wyoming.info import Describe, Info

from . import SpeechConfig
from .google_stt import (
    SAMPLE_RATE,
    SAMPLE_WIDTH,
    AudioStream,
    GoogleSpeechTranscriberAsync,
)

# `setup` uses these numbers to ask again only for what failed.
EXIT_CREDENTIALS = 10
EXIT_NETWORK = 11
EXIT_REQUEST = 12

_SECONDS = 15


def read_credentials(path: str) -> str | None:
    """Return what is wrong with the key, without showing anything of it."""
    if not path:
        return "The Google key is missing. Give the path of the JSON file in CREDENTIALS_FILE."
    try:
        service_account.Credentials.from_service_account_file(path)
    except OSError as error:
        return f"The Google key cannot be read ({error.strerror})."
    except ValueError, GoogleAuthError:
        return "That file is not the JSON key of a Google service account."
    return None


async def check(credentials_file: str, config: SpeechConfig) -> int:
    """Transcribe one second of silence with the real settings, so every part is tried."""
    audio = AudioStream()
    audio.put(bytes(SAMPLE_RATE * SAMPLE_WIDTH))
    audio.end()
    languages = config.languages_for(None)
    try:
        google_stt = GoogleSpeechTranscriberAsync.from_file(credentials_file)
        async with asyncio.timeout(_SECONDS):
            await google_stt.transcribe_streaming(
                audio, languages, config.model, config.single_utterance
            )
    except (Unauthorized, Forbidden, GoogleAuthError) as error:
        print(f"Google rejects the key: {_words(error)}")
        return EXIT_CREDENTIALS
    except InvalidArgument as error:
        print(f"Google does not accept the model or the languages: {_words(error)}")
        return EXIT_REQUEST
    except (ServiceUnavailable, TimeoutError) as error:
        print(f"Google cannot be reached: {_words(error)}")
        return EXIT_NETWORK
    except GoogleAPICallError as error:
        print(f"Google answers with an error: {_words(error)}")
        return EXIT_REQUEST
    print(f"Google answers (model: {config.model}, languages: {', '.join(languages)}).")
    return 0


def _words(error: Exception) -> str:
    text = error.message if isinstance(error, GoogleAPICallError) else str(error)
    return text or "it took too long"


async def is_healthy(uri: str) -> bool:
    """Tell whether the server answers. It does not ask Google, because that is not free."""
    parts = urlsplit(uri)
    local = {"0.0.0.0": "127.0.0.1", "::": "[::1]"}.get(parts.hostname or "")  # noqa: S104
    if local:
        uri = f"tcp://{local}:{parts.port}"
    try:
        async with asyncio.timeout(8), AsyncClient.from_uri(uri) as client:
            await client.write_event(Describe().event())
            event = await client.read_event()
            return event is not None and Info.is_type(event.type)
    except OSError, TimeoutError:
        return False
