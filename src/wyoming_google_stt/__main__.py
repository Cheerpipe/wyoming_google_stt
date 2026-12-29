"""The command line: run the server, check that Google answers or report health."""

import argparse
import asyncio
import logging
import os
import sys
from collections.abc import Sequence
from functools import partial

from pydantic import ValidationError
from wyoming.info import AsrModel, AsrProgram, Attribution, Info
from wyoming.server import AsyncServer

from . import SpeechConfig, __version__, supported_languages
from .checks import EXIT_CREDENTIALS, check, is_healthy, read_credentials
from .google_stt import GoogleSpeechTranscriberAsync
from .handler import GoogleEventHandler

EXIT_SETTINGS = 2
LEVELS = ("debug", "info", "warning", "error")
_LOGGER = logging.getLogger(__name__)


def _env(name: str, default: str) -> str:
    """Read a variable. An empty one counts as not set."""
    return os.environ.get(name, "").strip() or default


def _env_flag(name: str, default: bool = False) -> bool:
    return _env(name, str(default)).lower() in ("1", "true", "yes", "on")


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the options. Each one can come from the environment, and the command line wins."""
    parser = argparse.ArgumentParser(prog="google-stt", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "command",
        nargs="?",
        choices=("run", "check", "health"),
        default="run",
        help="run: start the server (default). check: ask Google for a very short transcription "
        "and explain what fails. health: tell whether the server answers",
    )
    parser.add_argument("--uri", default=_env("URI", "tcp://0.0.0.0:10300"), help="env: URI")
    parser.add_argument(
        "--credentials-file",
        default=_env("CREDENTIALS_FILE", ""),
        help="JSON key of a Google service account (env: CREDENTIALS_FILE)",
    )
    parser.add_argument(
        "--language",
        default=_env("LANGUAGE", "es-US"),
        help="language when Home Assistant does not say one (default: es-US, env: LANGUAGE)",
    )
    parser.add_argument(
        "--alternative-languages",
        nargs="*",
        # Here empty means something: only one language.
        default=os.environ.get("ALTERNATIVE_LANGUAGES", "en-US").replace(",", " ").split(),
        help="up to 3 other languages to detect (default: en-US, env: ALTERNATIVE_LANGUAGES)",
    )
    parser.add_argument(
        "--model",
        default=_env("MODEL", "latest_short"),
        help="Google STT V1 model (default: latest_short, env: MODEL)",
    )
    parser.add_argument(
        "--single-utterance",
        action=argparse.BooleanOptionalAction,
        default=not _env_flag("DISABLE_SINGLE_UTTERANCE"),
        help="let Google decide where the command ends (env: DISABLE_SINGLE_UTTERANCE)",
    )
    parser.add_argument(
        "--raw-audio",
        action=argparse.BooleanOptionalAction,
        default=_env_flag("RAW_AUDIO", True),
        help="ask for audio without noise reduction or gain control, as Google recommends "
        "(env: RAW_AUDIO)",
    )
    parser.add_argument(
        "--phrases",
        nargs="*",
        default=[item for item in _env("PHRASES", "").split(",") if item.strip()],
        help=argparse.SUPPRESS,  # they come with each request now; it only gives a warning
    )
    parser.add_argument(
        "--phrase-boost",
        type=float,
        default=_env("PHRASE_BOOST", "10"),
        help="weight of the phrases received with a request, 0-20 (default: 10, env: PHRASE_BOOST)",
    )
    parser.add_argument(
        "--names-boost",
        type=float,
        default=_env("NAMES_BOOST", "15"),
        help="weight of the names received with a request, 0-20 (default: 15, env: NAMES_BOOST)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=_env("TIMEOUT", "10"),
        help="seconds to wait for Google after the audio ends (default: 10, env: TIMEOUT)",
    )
    parser.add_argument(
        "--log-level",
        choices=LEVELS,
        type=str.lower,
        default=_env("LOG_LEVEL", "debug" if _env_flag("DEBUG_LOGGING") else "info"),
        help="debug also writes what was said (default: info, env: LOG_LEVEL)",
    )
    parser.add_argument(
        "--debug", action="store_const", const="debug", dest="log_level", help="same as debug level"
    )
    return parser.parse_args(arguments)


def build_info(model: str, raw_audio: bool = True) -> Info:
    """Build the information that Home Assistant reads when it loads the integration."""
    return Info(
        asr=[
            AsrProgram(
                name="google-stt",
                description="Google Cloud Speech-to-Text",
                attribution=Attribution(
                    name="Cheerpipe", url="https://github.com/Cheerpipe/wyoming_google_stt"
                ),
                version=__version__,
                installed=True,
                # Google ends most commands by itself, but the voice detection of Home Assistant
                # stays on: the first one to notice wins, and it also covers silence and noise.
                requires_external_vad=True,
                prefers_auto_gain_enabled=not raw_audio,
                prefers_noise_reduction_enabled=not raw_audio,
                models=[
                    AsrModel(
                        name=model,
                        description=f"Google Cloud Speech-to-Text ({model})",
                        attribution=Attribution(
                            name="Google Cloud", url="https://cloud.google.com/speech-to-text"
                        ),
                        version=None,
                        installed=True,
                        languages=supported_languages(),
                    )
                ],
            )
        ],
    )


async def serve(uri: str, credentials_file: str, config: SpeechConfig, info: Info) -> None:
    """Work until SIGTERM, which the Wyoming server handles."""
    google_stt = GoogleSpeechTranscriberAsync.from_file(credentials_file)
    server = AsyncServer.from_uri(uri)
    _LOGGER.info(
        "Version %s listening on %s (model: %s, languages: %s)",
        __version__,
        uri,
        config.model,
        ", ".join(config.languages_for(None)),
    )
    await server.run(partial(GoogleEventHandler, google_stt, info, config))
    _LOGGER.info("Stopped")


def main(arguments: Sequence[str] | None = None) -> int:
    options = parse_arguments(arguments)
    if options.command == "health":
        return 0 if asyncio.run(is_healthy(options.uri)) else 1

    try:
        config = SpeechConfig(
            language=options.language,
            alternative_languages=options.alternative_languages,
            model=options.model,
            single_utterance=options.single_utterance,
            phrase_boost=options.phrase_boost,
            names_boost=options.names_boost,
            timeout=options.timeout,
        )
    except ValidationError as error:
        print("The configuration is not right:", file=sys.stderr)
        for detail in error.errors():
            name = str(detail["loc"][0]).upper()
            print(f"  - {name}: {detail['msg'].removeprefix('Value error, ')}", file=sys.stderr)
        return EXIT_SETTINGS

    problem = read_credentials(options.credentials_file)
    if problem:
        print(problem, file=sys.stderr if options.command == "run" else sys.stdout)
        return EXIT_SETTINGS if options.command == "run" else EXIT_CREDENTIALS
    if options.command == "check":
        return asyncio.run(check(options.credentials_file, config))

    logging.basicConfig(
        level=options.log_level.upper(),
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    if options.log_level == "debug":
        _LOGGER.warning("The log level is debug: everything that is said is written here")
        for noisy in ("grpc", "google", "asyncio"):
            logging.getLogger(noisy).setLevel(logging.INFO)
    if options.phrases:
        _LOGGER.warning(
            "PHRASES is not used here anymore: write them in the .env of Wyoming Command Corrector"
        )
    info = build_info(config.model, options.raw_audio)
    try:
        asyncio.run(serve(options.uri, options.credentials_file, config, info))
    except KeyboardInterrupt:
        pass
    except OSError as error:
        _LOGGER.error("It cannot listen on %s: %s", options.uri, error.strerror or error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
