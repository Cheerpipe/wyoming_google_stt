# Configuration

[Español](../es/configuracion.md) · [Back to the start](../../README.md)

With the Google key and your language it works. Everything on this page is optional, and goes in the file
`.env`. After changing something, apply it with:

```bash
docker compose up -d
```

| Option | Starting value | What it is for |
|---|---|---|
| `PORT` | `10300` | Port where Home Assistant finds the server |
| `LANGUAGE` | `es-US` | Your language, with its country |
| `ALTERNATIVE_LANGUAGES` | `en-US` | Up to 3 other languages that Google may detect, separated by spaces |
| `MODEL` | `latest_short` | Google V1 model |
| `DISABLE_SINGLE_UTTERANCE` | `false` | Don't let Google decide where the command ends |
| `RAW_AUDIO` | `true` | Ask for the audio without noise reduction or gain control |
| `PHRASES` | | Phrases that Google should expect, separated by commas |
| `PHRASE_BOOST` | `10` | Weight of those phrases, from 0 to 20 |
| `NAMES_BOOST` | `15` | Weight of the names that arrive with a request, from 0 to 20 |
| `TIMEOUT` | `10` | Seconds to wait for Google after the audio ends |
| `LOG_LEVEL` | `info` | `error`, `warning`, `info` or `debug` |

If you change `RAW_AUDIO` or `MODEL`, also reload the integration in Home Assistant.

## When to change them

**`LANGUAGE`** matters less than it seems: Home Assistant says in each request the language of your voice
assistant. This one is used to complete it when it only says `es`, for example.

**`ALTERNATIVE_LANGUAGES`** is useful if at home you speak more than one. If not, leave it empty
(`ALTERNATIVE_LANGUAGES=`), so Google cannot take a short command for another language. The setup suggests
none.

**`RAW_AUDIO`** follows the [advice of Google](https://docs.cloud.google.com/speech-to-text/docs/best-practices),
which prefers audio without processing. Since 2026.12, ESPHome satellites with two audio channels can
send it. If yours is understood worse, change it to `false`.

**`PHRASES`** helps with words that Google does not expect, such as the name of a pet or a nickname:
`feed Pickles,patio lights`. Write the phrase as you would say it, and only add the ones that are understood
wrong: Google already knows the common words, and with high weights it starts hearing them where nobody said
them. They are sent to Google with each request. `./setup` asks about them too; if it is already installed,
answer that you don't want to keep the settings.

**`NAMES_BOOST`** only does something if a program sends names with the request. Home Assistant does not.
Wyoming Command Corrector does, with `SEND_NAMES_TO_STT=true`, and then the names of your devices and areas
also reach Google.

**`LOG_LEVEL=debug`** also writes everything that is said. With `info` there is only how long it took.

## Speed

Two things decide when the command has ended: Google, which listens to the words, and the voice detection
of Home Assistant, which waits for 0.7 seconds of silence. The first one that notices wins. That is why
`DISABLE_SINGLE_UTTERANCE` should stay in `false`, unless Google cuts you off when you pause.

The log says it for each command. `before the audio ended` means that Google won, and that you did not wait
for the silence:

```text
INFO    Transcribed before the audio ended (1.9 s of audio, language: es-US, with text)
```

In your satellite, **Finished speaking detection** changes how long Home Assistant waits:

- **Aggressive** (0.25 seconds) answers sooner, but it can cut you off when you pause.
- **Default** (0.7 seconds) takes about as long as Google to notice the end.
- **Relaxed** (1.25 seconds) does almost nothing by itself, because Google notices the end first. If you need
  longer pauses, also set `DISABLE_SINGLE_UTTERANCE=true`. Every command will then wait for the whole silence.

## The free minutes

Google [gives](https://cloud.google.com/speech-to-text/pricing) 60 minutes a month with V1 of its service,
the one used here, and counts by the second. The audio stops being sent when Google notices the end of the
command, and the log says how many seconds each one used.

V2, which has the Chirp models, is not used: its price list shows no free minutes. V1 is still current, and
Google has not announced an end for it.

Budget alerts only warn you. For a real limit, lower the quotas of the Speech-to-Text API in **IAM & Admin →
Quotas**.

## Without Docker

Each option also exists as an argument, and the argument wins. `google-stt --help` shows them all.
