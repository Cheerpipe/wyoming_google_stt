# Configuración

[English](../en/configuration.md) · [Volver al inicio](../../README.es.md)

Con la llave de Google y tu idioma ya funciona. Todo lo de esta página es opcional, y va en el archivo
`.env`. Después de cambiar algo, aplícalo con:

```bash
docker compose up -d
```

| Opción | Valor inicial | Para qué sirve |
|---|---|---|
| `PORT` | `10300` | Puerto donde Home Assistant encuentra al servidor |
| `LANGUAGE` | `es-US` | Tu idioma, con su país |
| `ALTERNATIVE_LANGUAGES` | `en-US` | Hasta 3 idiomas más que Google puede detectar, separados por espacios |
| `MODEL` | `latest_short` | Modelo V1 de Google |
| `DISABLE_SINGLE_UTTERANCE` | `false` | No dejar que Google decida dónde termina la orden |
| `RAW_AUDIO` | `true` | Pedir el audio sin reducción de ruido ni control de volumen |
| `PHRASE_BOOST` | `10` | Peso de las frases que llegan con una petición, de 0 a 20 |
| `NAMES_BOOST` | `15` | Peso de los nombres que llegan con una petición, de 0 a 20 |
| `TIMEOUT` | `10` | Segundos que se espera a Google cuando termina el audio |
| `LOG_LEVEL` | `info` | `error`, `warning`, `info` o `debug` |

Si cambias `RAW_AUDIO` o `MODEL`, recarga también la integración en Home Assistant.

## Cuándo conviene cambiarlas

**`LANGUAGE`** importa menos de lo que parece: Home Assistant dice en cada petición el idioma de tu
asistente de voz. Esta opción sirve para completarlo cuando solo dice `es`, por ejemplo.

**`ALTERNATIVE_LANGUAGES`** sirve si en tu casa hablan más de uno. Si no, déjala vacía
(`ALTERNATIVE_LANGUAGES=`), para que Google no pueda confundir una orden corta con otro idioma. La
instalación propone ninguno.

**`RAW_AUDIO`** sigue el [consejo de Google](https://docs.cloud.google.com/speech-to-text/docs/best-practices),
que prefiere el audio sin procesar. Desde 2026.12, los satélites ESPHome con dos canales de audio pueden
enviarlo así. Si al tuyo se le entiende peor, cámbiala a `false`.

**`PHRASE_BOOST` y `NAMES_BOOST`** solo hacen algo si un programa envía frases o nombres con la petición. Este
servidor solo se ocupa del audio: no conoce tu casa. Home Assistant no los envía, pero
[Wyoming Command Corrector](https://github.com/Cheerpipe/wyoming-command-corrector) sí. Ahí se eligen, con
`SEND_NAMES_TO_STT` y `PHRASES`, y también llegan a Google. Con pesos altos, Google empieza a oírlos donde
nadie los dijo.

Las versiones anteriores tenían aquí una opción `PHRASES`. Si la usabas, pásala al `.env` del corrector.

**`LOG_LEVEL=debug`** escribe además todo lo que se dice. Con `info` solo queda cuánto tomó.

## La velocidad

Dos cosas deciden cuándo terminó la orden: Google, que escucha las palabras, y la detección de voz de Home
Assistant, que espera 0,7 segundos de silencio. Gana la primera que se dé cuenta. Por eso conviene que
`DISABLE_SINGLE_UTTERANCE` siga en `false`, salvo que Google te corte cuando haces una pausa.

El registro lo dice en cada orden. `before the audio ended` significa que ganó Google, y que no esperaste
el silencio:

```text
INFO    Transcribed before the audio ended (1.9 s of audio, language: es-US, with text)
```

En tu satélite, **Detección de fin de habla** cambia cuánto espera Home Assistant:

- **Agresivo** (0,25 segundos) responde antes, pero puede cortarte si haces una pausa.
- **Predeterminado** (0,7 segundos) tarda más o menos lo mismo que Google en notar el final.
- **Relajado** (1,25 segundos) casi no sirve por sí solo, porque Google nota el final primero. Si necesitas
  pausas más largas, usa también `DISABLE_SINGLE_UTTERANCE=true`. Cada orden esperará entonces todo el
  silencio.

## Los minutos gratis

Google [regala](https://cloud.google.com/speech-to-text/pricing) 60 minutos al mes con la V1 de su servicio,
que es la que se usa aquí, y cuenta por segundo. El audio deja de enviarse cuando Google nota el final de la
orden, y el registro dice cuántos segundos usó cada una.

La V2, que tiene los modelos Chirp, no se usa: su lista de precios no muestra minutos gratis. La V1 sigue
vigente, y Google no ha anunciado su fin.

Las alertas de presupuesto solo avisan. Para un límite de verdad, baja las cuotas de la API Speech-to-Text
en **IAM y administración → Cuotas**.

## Sin Docker

Cada opción existe también como argumento, y el argumento manda. `google-stt --help` los muestra todos.
