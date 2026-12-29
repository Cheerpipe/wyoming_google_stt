"""The image, running for real. The key is invented, so nothing is asked to Google.

Build it first: docker build -t wyoming-google-stt:test .
"""

import json
import os
import subprocess
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from fakes.google import write_key

pytestmark = pytest.mark.container
IMAGE = os.environ.get("IMAGE", "wyoming-google-stt:test")
PROCESSES = """
for folder in /proc/[0-9]*; do
  echo "$(stat -c %u $folder) $(tr '\\0' ' ' < $folder/cmdline)"
done 2>/dev/null
"""


def docker(*arguments: str, check: bool = True) -> str:
    result = subprocess.run(
        ["docker", *arguments], capture_output=True, text=True, timeout=60, check=False
    )
    assert result.returncode == 0 or not check, result.stderr
    return result.stdout + result.stderr


@pytest.fixture
def name() -> Iterator[str]:
    """A disposable container. Only the ones created here are ever removed."""
    name = f"google-stt-test-{uuid.uuid4().hex[:8]}"
    yield name
    docker("rm", "--force", "--volumes", name, check=False)


def state(name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(docker("inspect", name, "--format={{json .State}}"))
    return result


def test_it_runs_without_privileges_and_stops_well(name: str, tmp_path: Path) -> None:
    key = write_key(tmp_path / "key.json")
    docker(
        "run",
        "--detach",
        f"--name={name}",
        "--security-opt=no-new-privileges:true",
        f"--volume={key}:/run/secrets/google_credentials:ro",
        "--env=CREDENTIALS_FILE=/run/secrets/google_credentials",
        IMAGE,
    )
    limit = time.monotonic() + 40
    while state(name)["Health"]["Status"] != "healthy":
        assert time.monotonic() < limit, docker("logs", name)
        time.sleep(0.5)

    processes = docker("exec", name, "sh", "-c", PROCESSES)
    owners = [line.split()[0] for line in processes.splitlines() if "google-stt run" in line]
    assert owners, processes
    assert "0" not in owners, processes

    start = time.monotonic()
    docker("stop", name)
    assert time.monotonic() - start < 10
    assert state(name)["ExitCode"] == 0, docker("logs", name)
    assert "PRIVATE KEY" not in docker("logs", name)


def test_without_a_key_it_stops_and_says_why(name: str) -> None:
    docker("run", "--detach", f"--name={name}", IMAGE)
    limit = time.monotonic() + 40
    while state(name)["Running"]:
        assert time.monotonic() < limit, docker("logs", name)
        time.sleep(0.2)
    assert state(name)["ExitCode"] == 2
    assert "The Google key is missing" in docker("logs", name)
