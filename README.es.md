# Wyoming Google STT

[English](README.md)

Un servicio de voz a texto (STT, el que escribe lo que dices) para el asistente de voz de Home
Assistant. Usa Google Cloud, que entiende bien muchos idiomas, y el protocolo Wyoming, que Home
Assistant ya conoce.

- **Responde rápido.** Le envía tu voz a Google mientras hablas, y le entrega el texto a Home Assistant
  apenas Google lo tiene, sin esperar el silencio del final.
- **Puede ser gratis para una casa.** Google regala 60 minutos al mes con la versión de su servicio que
  usa este proyecto.
- **Te dice qué está mal.** Si Google rechaza algo, Home Assistant muestra un error en su registro en vez
  de decir que nadie habló.

Tu voz sale de tu casa: Google recibe el audio de cada orden. Si no quieres eso, te conviene más un STT
local, como Whisper.

## Qué necesitas

- Home Assistant con un asistente de voz. Está probado con la versión 2026.12.
- Una cuenta de Google Cloud con la facturación activada, aunque no pases de los minutos gratis.
- Un computador que esté siempre encendido, con **Docker** y **Git**. Home Assistant tiene que poder
  conectarse con él.

## Instálalo

Primero consigue tu llave de Google: [estos son los pasos](docs/es/instalacion.md#la-llave-de-google).
Después copia este bloque en una terminal de ese computador:

```bash
git clone https://github.com/Cheerpipe/wyoming_google_stt.git && cd wyoming_google_stt && ./setup
```

Te hace unas pocas preguntas, en inglés, prueba la llave con Google en el momento y deja el servidor
funcionando.

Después, en Home Assistant:

1. Entra a **Ajustes → Dispositivos y servicios → Añadir integración → Wyoming Protocol** y escribe
   la dirección y el puerto que apareció al final de la instalación.
2. Entra a **Ajustes → Asistentes de voz**, abre el tuyo y, en **Voz a texto**, elige **google-stt**.

Funciona muy bien junto a
[Wyoming Command Corrector](https://github.com/Cheerpipe/wyoming-command-corrector), que arregla las
palabras que cualquier STT escribe mal.

## Los comandos de siempre

Ejecútalos dentro de la carpeta `wyoming_google_stt`.

Actualizarlo, sin volver a responder nada:

```bash
git pull && ./setup --yes
```

Ver lo que está haciendo:

```bash
docker compose logs -f
```

Comprobar que Google responde:

```bash
docker compose exec wyoming-google-stt google-stt check
```

Detenerlo. Antes elige otro STT en Home Assistant, o te quedarás sin voz:

```bash
docker compose down
```

## Para saber más

- [Instalación](docs/es/instalacion.md): la llave de Google, cómo actualizar desde una versión anterior y
  cómo instalarlo a mano.
- [Configuración](docs/es/configuracion.md): todas las opciones, la velocidad y los minutos gratis.
- [Problemas frecuentes](docs/es/problemas.md): no conecta, te corta o demora.
- [Contribuir](docs/es/contribuir.md): probar un cambio.

## Gracias

A **sdetweil** por [wyoming-google](https://github.com/sdetweil/wyoming-google), el proyecto del que nació
este.
