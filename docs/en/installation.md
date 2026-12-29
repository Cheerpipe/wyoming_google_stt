# Installation

[Español](../es/instalacion.md) · [Back to the start](../../README.md)

The short way is in the [README](../../README.md): one block to copy, and `./setup` does the rest.
This page explains each part, and how to do it by hand if you prefer to.

## The Google key

Google needs to know who is asking. The key is a JSON file that only opens the speech-to-text:

1. Open the [Google Cloud console](https://console.cloud.google.com/) and create a project, or choose
   one you already have. Turn on **billing** for it.
2. In **APIs & Services**, look for **Cloud Speech-to-Text API** and choose **Enable**.
3. In **IAM & Admin → Service Accounts**, choose **Create service account**. Give it a name, and only
   this role: **Cloud Speech Client**.
4. Open the account you created and, in **Keys**, choose **Add key → Create new key → JSON**. The file
   is downloaded.

Whoever has that file can spend your minutes, so take care of it as you would of a password. `./setup`
saves it in `secrets/credentials.json`, which only your user can read. It is never in the image, in
`.env` or in the log.

## Add it to Home Assistant

1. Go to **Settings → Devices & services → Add integration** and look for **Wyoming Protocol**.
2. Enter the address of the computer and the port, which is 10300 unless you changed it. Don't use
   `localhost`.
3. Go to **Settings → Voice assistants**, open your assistant and, in **Speech-to-text**, choose
   **google-stt**.

If you use Wyoming Command Corrector, Home Assistant connects to the corrector and the corrector to this
server: its `STT_URI` is the address of this one, such as `tcp://192.168.1.20:10300`.

## Update from version 0.1 or earlier

The files have changed place. Inside the folder of the project:

```bash
git pull && ./setup
```

- `credentials.json` goes to `secrets/credentials.json`. The setup suggests the one you had.
- `docker-compose.yaml` is now `compose.yaml`, and your settings live in `.env`. If you had changed
  something in the old file, Git will warn you: write those values down, restore it with
  `git checkout docker-compose.yaml` and enter them in the setup.
- The variables keep their names, and the port is still 10300.
- **Then reload the integration** in Home Assistant, in **Settings → Devices & services → Wyoming
  Protocol**. It only reads what the server offers when it loads. If you use Wyoming Command Corrector,
  reload that one.

If you had installed it in another folder, stop the old one first, because both use the same port.

## Install it by hand

```bash
git clone https://github.com/Cheerpipe/wyoming_google_stt.git
cd wyoming_google_stt
cp .env.example .env
mkdir -p secrets
```

Save your key as `secrets/credentials.json`, protect it and review `.env`:

```bash
chmod 600 secrets/credentials.json
```

Start it, and check from inside the container that Google answers:

```bash
docker compose up -d --build
docker compose exec wyoming-google-stt google-stt check
```

There are no published images yet, so it is built on your computer. When there are, the
[example](../../examples/compose.yaml) shows how to use them.

## Security

The Wyoming protocol has no password and no encryption. Keep the port in your home network and never
open it to the internet: anyone who reaches it could spend your minutes. The program runs without
privileges; only the step that prepares the key uses root inside the container.
