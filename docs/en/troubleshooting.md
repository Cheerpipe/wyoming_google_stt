# Troubleshooting

[Español](../es/problemas.md) · [Back to the start](../../README.md)

Start with these two. The first one asks Google; the second one shows what is happening:

```bash
docker compose exec wyoming-google-stt google-stt check
docker compose logs --tail 50
```

## It doesn't connect

**`Google rejects the key`.** What comes next is the explanation of Google. Usually the **Cloud
Speech-to-Text API** is not enabled in that project, billing is off, the account does not have the **Cloud
Speech Client** role, or the key was deleted. Run `./setup` to enter another one.

**`Google does not accept the model or the languages`.** Not every model exists in every language. Go back
to `latest_short`, or review the
[list](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages).

**`Google cannot be reached`.** The computer has no Internet connection, or a firewall blocks
`speech.googleapis.com`.

**Home Assistant cannot connect when you add the integration.** Check that you entered the address of that
computer and not `localhost`, that its firewall allows port 10300 and that both are in the same network.

## It cuts me off before I finish

Google thought that a pause was the end. Try `DISABLE_SINGLE_UTTERANCE=true`: then only Home Assistant
decides, and it takes a little longer to answer. For pauses of about a second, also choose **Relaxed** in
**Finished speaking detection**, in your satellite: it does almost nothing without the other change.

## It is slow

Look at the log. If it says `before the audio ended`, the text went out as soon as possible, and what is
slow comes later: the language model or the voice that answers. If it always says `ms after the audio`, Google
is not noticing the end first: review that `DISABLE_SINGLE_UTTERANCE` is `false`.

## It understands badly

- If at home you speak only one language, leave `ALTERNATIVE_LANGUAGES` empty.
- Compare with `RAW_AUDIO=false`, and reload the integration.
- For the names and phrases of your home, use
  [Wyoming Command Corrector](https://github.com/Cheerpipe/wyoming-command-corrector).

## The container stops

It does so on purpose in two cases, and the log explains the reason in both: an option or the key is wrong,
or the program failed five times in a minute.
