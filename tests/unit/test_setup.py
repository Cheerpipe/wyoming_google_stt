"""./setup with a fake Docker, answering its questions through a real terminal."""

import os
import pty
import re
import select
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
KEY = '{"key": "good.secret"}'


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


PORT = free_port()  # the usual one may be taken by a real server in this computer
CONFIGURED = f"""# mine
LANGUAGE=es-CL
ALTERNATIVE_LANGUAGES=
#PORT=10300
PORT={PORT}
TIMEOUT=8
"""

# It knows one good key and rejects one language.
FAKE_DOCKER = r"""#!/bin/sh
state=$FAKE_STATE
echo "$*" >>"$state/log"
value() { # value NAME: from the options if it is there, or from .env
	name=$1; shift
	for option in "$@"; do
		case $option in "$name="*) echo "${option#*=}"; return ;; esac
	done
	sed -n "s/^$name=//p" .env 2>/dev/null
}
check() {
	file=secrets/credentials.json
	for option in "$@"; do
		case $option in *:/run/key.json:ro) file=${option%:/run/key.json:ro} ;; esac
	done
	[ ! -f "$state/offline" ] || { echo "Google cannot be reached: it took too long"; exit 11; }
	grep -q good.secret "$file" || { echo "Google rejects the key: unknown"; exit 10; }
	if [ "$(value LANGUAGE "$@")" = xx-XX ]; then
		echo "Google does not accept the model or the languages: xx-XX"; exit 12
	fi
	echo "Google answers."
}
case "$*" in
info) [ ! -f "$state/docker-is-off" ] ;;
"compose version --short") echo 2.30.0 ;;
"version -f"*) echo 29.0 ;;
"compose --progress plain build")
	[ ! -f "$state/build-fails" ] || { echo "no space left"; exit 1; } ;;
"compose up"*) touch "$state/running" ;;
"compose ps"*) [ ! -f "$state/running" ] || echo id ;;
"compose port"*) [ ! -f "$state/running" ] || echo "0.0.0.0:$(value PORT)" ;;
"compose logs"*) echo "the log" ;;
"compose exec"*health)
	if [ -f "$state/dies" ]; then rm "$state/running"; exit 1; fi
	[ -f "$state/running" ] ;;
"compose exec"*check) check ;;
"ps -q --filter publish="*) ;;
"run "*check) check "$@" ;;
*) echo "unexpected: $*" >&2; exit 64 ;;
esac
"""


# Makes the terminal the one of the process, so /dev/tty exists as it does for a person.
IN_A_TERMINAL = """
import fcntl, os, termios
fcntl.ioctl(0, termios.TIOCSCTTY, 0)
os.execv("/bin/bash", ["bash", "setup"])
"""


class Folder:
    """A fresh copy of the project, with a Docker that does not exist."""

    def __init__(self, base: Path) -> None:
        self.path, self.state, tools = base / "project", base / "state", base / "bin"
        for folder in (self.path, self.state, tools):
            folder.mkdir()
        for name in ("setup", ".env.example", "compose.yaml"):
            shutil.copy(ROOT / name, self.path / name)
        (tools / "docker").write_text(FAKE_DOCKER)
        (tools / "docker").chmod(0o755)
        self.environment = {
            "PATH": f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": str(base),
            "FAKE_STATE": str(self.state),
            "LC_ALL": "en_US.UTF-8",
        }

    @property
    def env(self) -> str:
        return (self.path / ".env").read_text()

    @property
    def key(self) -> Path:
        return self.path / "secrets" / "credentials.json"

    def configure(self, key: str = KEY) -> None:
        (self.path / ".env").write_text(CONFIGURED)
        self.key.parent.mkdir()
        self.key.write_text(key)

    def unattended(self) -> tuple[int, str]:
        result = subprocess.run(
            ["/bin/bash", "setup", "--yes"],
            cwd=self.path,
            env=self.environment,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
        return result.returncode, self._reviewed(result.stdout + result.stderr)

    def talk(self, *answers: tuple[str, str]) -> tuple[int, str]:
        """Answer each question when it appears."""
        terminal, inside = pty.openpty()
        child = subprocess.Popen(
            [sys.executable, "-c", IN_A_TERMINAL],
            cwd=self.path,
            env=self.environment,
            stdin=inside,
            stdout=inside,
            stderr=inside,
            start_new_session=True,
        )
        os.close(inside)
        output, seen = "", 0
        for question, answer in answers:
            while question not in output[seen:]:
                piece = self._read(terminal)
                assert piece, f"{question!r} was not asked:\n{output}"
                output += piece
            seen = output.index(question, seen) + len(question)
            time.sleep(0.05)  # `read -s` hides the text only once it starts waiting
            os.write(terminal, f"{answer}\n".encode())
        while piece := self._read(terminal):
            output += piece
        os.close(terminal)
        return child.wait(timeout=10), self._reviewed(output)

    @staticmethod
    def _read(terminal: int) -> str:
        if not select.select([terminal], [], [], 15)[0]:
            return ""
        try:
            return os.read(terminal, 65536).decode(errors="replace")
        except OSError:  # this is how Linux says that the other side has finished
            return ""

    def _reviewed(self, output: str) -> str:
        """Whatever happens, a key is never shown nor given to Docker as an option."""
        places = [output, (self.state / "log").read_text() if self._called else ""]
        places += [path.read_text() for path in self.path.glob(".env*")]
        for text in places:
            assert ".secret" not in text, text
        assert "unexpectedly" not in output, output
        assert not (self.path / "secrets" / "credentials.new").exists()
        return re.sub(r"\x1b\[\d*m", "", output)

    @property
    def _called(self) -> bool:
        return (self.state / "log").exists()


@pytest.fixture
def folder(tmp_path: Path) -> Folder:
    return Folder(tmp_path)


ENTER = ""


def test_new_install(folder: Folder) -> None:
    downloads = folder.path / "my downloads"
    downloads.mkdir()
    (downloads / "good.json").write_text(KEY)
    (downloads / "bad.json").write_text("{}")
    code, output = folder.talk(
        ("Path of the JSON file", "/does/not/exist.json"),
        ("Path of the JSON file", f"'{downloads}/bad.json'"),
        (
            "Path of the JSON file",
            f"{folder.path}/my\\ downloads/good.json ",
        ),
        ("Your language", "xx-XX"),
        ("other languages, or none", ENTER),
        ("Your language", "es-CL"),
        ("other languages, or none", "en-US, pt-BR"),
        ("Phrases separated by commas", 'say "hi"'),
        ("Phrases separated by commas", "dale comida a Ñoño,modo cine"),
        ("Port for the server", str(PORT)),
    )
    assert code == 0, output
    assert "There is no file /does/not/exist.json" in output
    assert "rejects the key" in output
    assert "does not accept the model or the languages" in output
    assert "Add integration → Wyoming Protocol" in output
    assert f"Port: {PORT}" in output
    assert folder.key.read_text() == KEY
    assert folder.key.stat().st_mode & 0o777 == 0o600
    changed = set(folder.env.splitlines()) - set((ROOT / ".env.example").read_text().splitlines())
    assert "without quotes" in output
    assert changed == {
        "LANGUAGE=es-CL",
        "ALTERNATIVE_LANGUAGES=en-US  pt-BR",
        "PHRASES=dale comida a Ñoño,modo cine",
        f"PORT={PORT}",
    }


def test_the_key_of_an_earlier_version(folder: Folder) -> None:
    (folder.path / "credentials.json").write_text(KEY)
    code, output = folder.unattended()
    assert code == 0, output
    assert folder.key.read_text() == KEY


def test_running_it_again_keeps_or_changes_the_settings(folder: Folder) -> None:
    folder.configure()
    code, output = folder.talk(("Keep the settings", ENTER))
    assert code == 0, output
    assert folder.env == CONFIGURED

    code, output = folder.talk(
        ("Keep the settings", "n"),
        ("Your language", "es-US"),
        ("other languages, or none", ENTER),
        ("Phrases separated by commas", ENTER),
        ("Port for the server", ENTER),
    )
    assert code == 0, output
    assert folder.env == CONFIGURED.replace("es-CL", "es-US")
    assert (folder.path / ".env.bak").read_text() == CONFIGURED


@pytest.mark.parametrize(
    ("before", "answer", "after"),
    [
        ("PHRASES=modo cine\n", ENTER, "PHRASES=modo cine\n"),
        ('PHRASES="modo cine"\n', ENTER, 'PHRASES="modo cine"\n'),
        ("PHRASES=modo cine\n", "none", "PHRASES=\n"),
        ("PHRASES=modo cine\n", "a dormir", "PHRASES=a dormir\n"),
        ("", "a dormir", "PHRASES=a dormir\n"),
    ],
)
def test_the_phrases_can_be_kept_changed_or_removed(
    folder: Folder, before: str, answer: str, after: str
) -> None:
    folder.configure()
    (folder.path / ".env").write_text(CONFIGURED + before)
    code, output = folder.talk(
        ("Keep the settings", "n"),
        ("Your language", ENTER),
        ("other languages, or none", ENTER),
        ("Phrases separated by commas", answer),
        ("Port for the server", ENTER),
    )
    assert code == 0, output
    assert folder.env == CONFIGURED + after


def test_update_without_questions(folder: Folder) -> None:
    folder.configure()
    code, output = folder.unattended()
    assert code == 0, output
    assert "up to date" in output
    assert folder.env == CONFIGURED


def test_without_a_key(folder: Folder) -> None:
    code, output = folder.unattended()
    assert code == 1
    assert "The Google key is missing" in output


def test_a_key_that_stopped_working(folder: Folder) -> None:
    folder.configure(key="{}")
    (folder.path / "new.json").write_text(KEY)
    code, output = folder.unattended()
    assert code == 1
    assert "is running, but" in output
    code, output = folder.talk(
        ("Keep the settings", ENTER),
        ("Change that setting", ENTER),
        ("Path of the JSON file", "new.json"),
    )
    assert code == 0, output
    assert folder.key.read_text() == KEY


def test_when_something_else_is_the_problem(folder: Folder) -> None:
    folder.configure()
    for problem, explanation in (
        ("offline", "Google cannot be reached"),
        ("dies", "The server stopped"),
        ("build-fails", "no space left"),
        ("docker-is-off", "Docker does not answer"),
    ):
        (folder.state / problem).touch()
        code, output = folder.unattended()
        assert code == 1
        assert explanation in output
