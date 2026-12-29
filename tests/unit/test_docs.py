"""The guides have to tell the truth: links, options and examples are checked."""

import re
import unicodedata
from pathlib import Path

import pytest
import yaml

from wyoming_google_stt.__main__ import parse_arguments

ROOT = Path(__file__).resolve().parents[2]
PAIRS = {
    "README.md": "README.es.md",
    "docs/en/installation.md": "docs/es/instalacion.md",
    "docs/en/configuration.md": "docs/es/configuracion.md",
    "docs/en/troubleshooting.md": "docs/es/problemas.md",
    "docs/en/contributing.md": "docs/es/contribuir.md",
}
GUIDES = [*PAIRS, *PAIRS.values()]


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def anchors(text: str) -> set[str]:
    """The name GitHub gives to each heading."""
    titles = re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-") for title in titles}


def test_every_guide_is_in_both_languages() -> None:
    written = {str(path.relative_to(ROOT)) for path in (ROOT / "docs").glob("e[ns]/*.md")}
    assert written | {"README.md", "README.es.md"} == set(GUIDES)


@pytest.mark.parametrize("name", GUIDES)
def test_links(name: str) -> None:
    for link in re.findall(r"\]\(([^)]+)\)", read(name)):
        if link.startswith("http"):
            continue
        path, _, anchor = link.partition("#")
        target = (ROOT / name).parent / path if path else ROOT / name
        assert target.exists(), link
        if anchor:
            found = anchors(target.read_text(encoding="utf-8"))
            assert unicodedata.normalize("NFC", anchor) in found, (link, found)


@pytest.mark.parametrize("name", ["docs/en/configuration.md", "docs/es/configuracion.md"])
def test_options(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = re.findall(r"^\| `([A-Z_]+)` \| (?:`([^`]*)`)? ?\|", read(name), re.MULTILINE)
    documented = dict(rows)
    example = dict(re.findall(r"^#?([A-Z_]+)=(.*)$", read(".env.example"), re.MULTILINE))
    assert documented == example
    # What the guide calls the starting value is what the program does without the option.
    for option in documented:
        monkeypatch.delenv(option, raising=False)
    without = parse_arguments([])
    for option, value in documented.items():
        monkeypatch.setenv(option, value)
    assert parse_arguments([]) == without


def test_both_compose_files_agree() -> None:
    ours, example = (
        yaml.safe_load(read(name))["services"]["wyoming-google-stt"]
        for name in ("compose.yaml", "examples/compose.yaml")
    )
    assert ours.keys() - example.keys() == {"build", "env_file"}
    assert ours["secrets"] == example["secrets"]
    assert ours["security_opt"] == example["security_opt"]
