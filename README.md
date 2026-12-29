# Wyoming Google STT

[Español](README.es.md)

A speech-to-text (STT, the service that turns your voice into text) for the voice assistant of Home
Assistant. It uses Google Cloud, which understands many languages well, and the Wyoming protocol,
which Home Assistant already speaks.

- **It answers quickly.** It sends your voice to Google while you speak, and gives the text to Home
  Assistant as soon as Google has it, without waiting for the silence at the end.
- **It can be free for a home.** Google gives 60 minutes a month with the version of its service that
  this project uses.
- **It tells you what is wrong.** If Google rejects something, Home Assistant shows an error in its
  log instead of saying that nobody spoke.

Your voice leaves your home: Google receives the audio of each command. If you don't want that, a local
speech-to-text such as Whisper is a better choice.

## What you need

- Home Assistant with a voice assistant. It is tested with version 2026.12.
- A Google Cloud account with billing turned on, even if you stay within the free minutes.
- A computer that is always on, with **Docker** and **Git**. Home Assistant has to reach it.

## Install it

First, get your Google key: [these are the steps](docs/en/installation.md#the-google-key). Then copy
this block into a terminal on that computer:

```bash
git clone https://github.com/Cheerpipe/wyoming_google_stt.git && cd wyoming_google_stt && ./setup
```

It asks a few questions, tries the key with Google right away and leaves the server running.

Then, in Home Assistant:

1. Go to **Settings → Devices & services → Add integration → Wyoming Protocol** and enter the
   address and the port that the setup showed at the end.
2. Go to **Settings → Voice assistants**, open yours and, in **Speech-to-text**, choose
   **google-stt**.

It works well together with
[Wyoming Command Corrector](https://github.com/Cheerpipe/wyoming-command-corrector), which fixes the
words that any speech-to-text gets wrong.

## Everyday commands

Run them inside the `wyoming_google_stt` folder.

Update it, without answering anything again:

```bash
git pull && ./setup --yes
```

See what it is doing:

```bash
docker compose logs -f
```

Check that Google answers:

```bash
docker compose exec wyoming-google-stt google-stt check
```

Stop it. Choose another speech-to-text in Home Assistant first, or your voice will not work:

```bash
docker compose down
```

## Learn more

- [Installation](docs/en/installation.md): the Google key, updating from an earlier version, and
  installing by hand.
- [Configuration](docs/en/configuration.md): every option, speed, and the free minutes.
- [Troubleshooting](docs/en/troubleshooting.md): it doesn't connect, cuts you off, or is slow.
- [Contributing](docs/en/contributing.md): testing a change.

## Thanks

To **sdetweil** for [wyoming-google](https://github.com/sdetweil/wyoming-google), the project this one
started from.
