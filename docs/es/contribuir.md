# Contribuir

[English](../en/contributing.md) · [Volver al inicio](../../README.es.md)

Necesitas [uv](https://docs.astral.sh/uv/), que también se encarga de Python. Un solo comando da formato,
revisa y prueba todo, con un Google simulado que no cuesta nada:

```bash
scripts/check --fix
```

Antes de cada commit, este busca llaves y datos privados:

```bash
scripts/check-private
```

Estos necesitan Docker. Las dos primeras líneas prueban la imagen, y la última conecta la integración real de
Home Assistant con este servidor:

```bash
docker build -t wyoming-google-stt:test .
uv run pytest -m container
uv run pytest -m contract
```

## Reglas que un cambio tiene que respetar

- Cada petición recibe exactamente una respuesta: un texto o un error.
- El texto sale apenas Google lo tiene, sin esperar el final del audio.
- Lo que se dice en casa solo se escribe con `LOG_LEVEL=debug`, y la llave nunca.

El código, sus comentarios y los commits se escriben en inglés, con
[Conventional Commits](https://www.conventionalcommits.org). Las guías se escriben en inglés y en español.
