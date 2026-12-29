"""The options, wherever they come from."""

from pathlib import Path

import pytest

from fakes.google import write_key
from wyoming_google_stt import SpeechConfig, __version__
from wyoming_google_stt.__main__ import main, parse_arguments
from wyoming_google_stt.checks import read_credentials
from wyoming_google_stt.google_stt import MAX_CHUNK_BYTES, AudioStream, build_speech_contexts

VARIABLES = [
    "URI",
    "CREDENTIALS_FILE",
    "LANGUAGE",
    "ALTERNATIVE_LANGUAGES",
    "MODEL",
    "DISABLE_SINGLE_UTTERANCE",
    "RAW_AUDIO",
    "PHRASES",
    "PHRASE_BOOST",
    "NAMES_BOOST",
    "TIMEOUT",
    "LOG_LEVEL",
    "DEBUG_LOGGING",
]


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in VARIABLES:
        monkeypatch.delenv(name, raising=False)


def test_version() -> None:
    assert __version__ != "0.0.0"


def test_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALTERNATIVE_LANGUAGES", "")
    monkeypatch.setenv("PHRASES", "modo cine, buenas noches")
    monkeypatch.setenv("PHRASE_BOOST", "7")
    monkeypatch.setenv("MODEL", "")
    monkeypatch.setenv("RAW_AUDIO", "false")
    monkeypatch.setenv("DEBUG_LOGGING", "TRUE")  # the name it had before LOG_LEVEL
    options = parse_arguments([])
    assert options.alternative_languages == []
    assert options.phrases == ["modo cine", " buenas noches"]
    assert options.phrase_boost == 7
    assert options.model == "latest_short"
    assert options.raw_audio is False
    assert options.log_level == "debug"


def test_the_options_of_before_still_work() -> None:
    options = parse_arguments(
        ["--credentials-file", "x", "--phrases", "a b", "c", "--no-single-utterance", "--debug"]
    )
    assert (options.command, options.phrases) == ("run", ["a b", "c"])
    assert (options.single_utterance, options.log_level) == (False, "debug")


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (None, ["es-US", "en-US"]),
        ("es", ["es-US", "en-US"]),
        ("es-CL", ["es-CL", "es-US", "en-US"]),
        ("en", ["en-US", "es-US"]),
        ("xx", ["es-US", "en-US"]),
    ],
)
def test_languages(requested: str | None, expected: list[str]) -> None:
    config = SpeechConfig(language="es-US", alternative_languages=["en-US"])
    assert config.languages_for(requested) == expected


def test_wrong_settings(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--language", "es-XX", "--phrase-boost", "50"]) == 2
    message = capsys.readouterr().err
    assert "LANGUAGE: Unsupported language code: es-XX" in message
    assert "PHRASE_BOOST: Boost must be between 0 and 20" in message


def test_the_phrases_of_before_only_give_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def nothing(*_: object) -> None: ...

    monkeypatch.setattr("wyoming_google_stt.__main__.serve", nothing)
    monkeypatch.setenv("CREDENTIALS_FILE", str(write_key(tmp_path / "key.json")))
    assert main([]) == 0
    assert "PHRASES" not in caplog.text
    monkeypatch.setenv("PHRASES", "modo cine")
    assert main([]) == 0
    assert "PHRASES is not used here anymore" in caplog.text


def test_key(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good = write_key(tmp_path / "key.json")
    assert read_credentials(str(good)) is None
    other = tmp_path / "other.json"
    other.write_text('{"type": "authorized_user"}')
    assert "not the JSON key" in str(read_credentials(str(other)))
    assert "cannot be read" in str(read_credentials(str(tmp_path / "nothing.json")))
    assert main(["run"]) == 2
    assert main(["check"]) == 10
    assert "key is missing" in capsys.readouterr().out


async def test_audio_stream() -> None:
    audio = AudioStream()
    audio.put(b"a" * (MAX_CHUNK_BYTES + 1))
    audio.end()
    audio.put(b"late")
    for _ in range(2):  # another attempt gets the same
        assert [len(chunk) async for chunk in audio.chunks()] == [MAX_CHUNK_BYTES, 1]
    audio.close()
    assert [chunk async for chunk in audio.chunks()] == []


def test_limits_of_the_phrases() -> None:
    sets = [([f"{n:0100}" for n in range(1500)], 5.0), (["x" * 101, "short"], 0.0)]
    contexts = build_speech_contexts(sets)
    assert sum(len(phrase) for context in contexts for phrase in context.phrases) <= 100_000
    assert len(contexts[0].phrases) == 1000
