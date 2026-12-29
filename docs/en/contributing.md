# Contributing

[Español](../es/contribuir.md) · [Back to the start](../../README.md)

You need [uv](https://docs.astral.sh/uv/), which also takes care of Python. One command formats, checks and
tests everything, with a simulated Google that costs nothing:

```bash
scripts/check --fix
```

Before each commit, this one looks for keys and private data:

```bash
scripts/check-private
```

These need Docker. The first two lines test the image, and the last one connects the real integration of Home
Assistant to this server:

```bash
docker build -t wyoming-google-stt:test .
uv run pytest -m container
uv run pytest -m contract
```

## Rules a change has to respect

- Each request gets exactly one answer: a text or an error.
- The text goes out as soon as Google has it, without waiting for the end of the audio.
- What is said at home is only written with `LOG_LEVEL=debug`, and the key never is.

The code, its comments and the commits are written in English, with
[Conventional Commits](https://www.conventionalcommits.org). The guides are written in English and Spanish.
