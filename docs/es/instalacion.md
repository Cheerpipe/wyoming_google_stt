# Instalación

[English](../en/installation.md) · [Volver al inicio](../../README.es.md)

El camino corto está en el [README](../../README.es.md): un bloque para copiar, y `./setup` hace el
resto. Aquí se explica cada parte, y cómo hacerlo a mano si lo prefieres.

## La llave de Google

Google necesita saber quién pregunta. La llave es un archivo JSON que solo abre el servicio de voz a
texto:

1. Abre la [consola de Google Cloud](https://console.cloud.google.com/) y crea un proyecto, o elige uno
   que ya tengas. Actívale la **facturación**.
2. En **APIs y servicios**, busca **Cloud Speech-to-Text API** y elige **Habilitar**.
3. En **IAM y administración → Cuentas de servicio**, elige **Crear cuenta de servicio**. Ponle un nombre
   y solo este rol: **Cliente de Cloud Speech** (Cloud Speech Client).
4. Abre la cuenta que creaste y, en **Claves**, elige **Agregar clave → Crear clave nueva → JSON**. El
   archivo se descarga.

Quien tenga ese archivo puede gastar tus minutos, así que cuídalo como una contraseña. `./setup` lo guarda
en `secrets/credentials.json`, que solo tu usuario puede leer. Nunca queda en la imagen, en `.env` ni en
el registro.

## Agrégalo a Home Assistant

1. Entra a **Ajustes → Dispositivos y servicios → Añadir integración** y busca **Wyoming Protocol**.
2. Escribe la dirección del computador y el puerto, que es 10300 si no lo cambiaste. No uses `localhost`.
3. Entra a **Ajustes → Asistentes de voz**, abre tu asistente y, en **Voz a texto**, elige **google-stt**.

Si usas Wyoming Command Corrector, Home Assistant se conecta al corrector y el corrector a este servidor:
su `STT_URI` es la dirección de este, como `tcp://192.168.1.20:10300`.

## Actualiza desde la versión 0.1 o una anterior

Los archivos cambiaron de lugar. Dentro de la carpeta del proyecto:

```bash
git pull && ./setup
```

- `credentials.json` pasa a `secrets/credentials.json`. La instalación te propone el que tenías.
- `docker-compose.yaml` ahora es `compose.yaml`, y tus opciones viven en `.env`. Si habías cambiado algo
  en el archivo antiguo, Git te avisará: anota esos valores, restáuralo con
  `git checkout docker-compose.yaml` y escríbelos en la instalación.
- Las variables conservan su nombre, y el puerto sigue siendo 10300.
- **Después recarga la integración** en Home Assistant, en **Ajustes → Dispositivos y servicios → Wyoming
  Protocol**. Solo lee lo que ofrece el servidor al cargarse. Si usas Wyoming Command Corrector, recarga
  la de ese.

Si lo habías instalado en otra carpeta, detén primero el antiguo, porque ambos usan el mismo puerto.

## Instálalo a mano

```bash
git clone https://github.com/Cheerpipe/wyoming_google_stt.git
cd wyoming_google_stt
cp .env.example .env
mkdir -p secrets
```

Guarda tu llave como `secrets/credentials.json`, protégela y revisa `.env`, que está en inglés:

```bash
chmod 600 secrets/credentials.json
```

Inícialo y comprueba desde el contenedor que Google responde:

```bash
docker compose up -d --build
docker compose exec wyoming-google-stt google-stt check
```

Todavía no hay imágenes publicadas, así que se construye en tu computador. Cuando las haya, el
[ejemplo](../../examples/compose.yaml) muestra cómo usarlas.

## Seguridad

El protocolo Wyoming no tiene contraseña ni cifrado. Mantén el puerto en tu red local y nunca lo abras a
internet: cualquiera que llegue a él podría gastar tus minutos. El programa funciona sin privilegios; solo
el paso que prepara la llave usa root dentro del contenedor.
