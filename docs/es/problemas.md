# Problemas frecuentes

[English](../en/troubleshooting.md) · [Volver al inicio](../../README.es.md)

Empieza por estos dos. El primero le pregunta a Google; el segundo muestra qué está pasando:

```bash
docker compose exec wyoming-google-stt google-stt check
docker compose logs --tail 50
```

Los mensajes están en inglés; aquí se explica qué significan.

## No conecta

**`Google rejects the key`: Google rechaza la llave.** Lo que sigue es la explicación de Google. Lo habitual
es que la **Cloud Speech-to-Text API** no esté habilitada en ese proyecto, que la facturación esté apagada,
que la cuenta no tenga el rol **Cliente de Cloud Speech** o que la llave se haya eliminado. Ejecuta `./setup`
para poner otra.

**`Google does not accept the model or the languages`: no acepta el modelo o los idiomas.** No todos los
modelos existen en todos los idiomas. Vuelve a `latest_short`, o revisa la
[lista](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages).

**`Google cannot be reached`: no se puede llegar a Google.** El computador no tiene internet, o un
cortafuegos bloquea `speech.googleapis.com`.

**Home Assistant no logra conectar al agregar la integración.** Revisa que escribiste la dirección de ese
computador y no `localhost`, que su cortafuegos permite el puerto 10300 y que ambos están en la misma red.

## Me corta antes de terminar

Google creyó que una pausa era el final. Prueba con `DISABLE_SINGLE_UTTERANCE=true`: así decide solo Home
Assistant, y tarda un poco más en responder. Para pausas de cerca de un segundo, elige además **Relajado** en
**Detección de fin de habla**, en tu satélite: sin el otro cambio, casi no sirve.

## Demora

Mira el registro. Si dice `before the audio ended`, el texto salió lo antes posible, y lo lento viene
después: el modelo de lenguaje o la voz que responde. Si siempre dice `ms after the audio`, Google no está
notando el final primero: revisa que `DISABLE_SINGLE_UTTERANCE` esté en `false`.

## Entiende mal

- Si en tu casa hablan un solo idioma, deja vacía `ALTERNATIVE_LANGUAGES`.
- Compara con `RAW_AUDIO=false`, y recarga la integración.
- Para los nombres y las frases de tu casa, usa
  [Wyoming Command Corrector](https://github.com/Cheerpipe/wyoming-command-corrector).

## El contenedor se detiene

Lo hace a propósito en dos casos, y en ambos el registro explica el motivo: una opción o la llave está mal,
o el programa falló cinco veces en un minuto.
