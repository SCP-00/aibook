<div align="center">

# 📚 AIbook — Audiobook Studio

**Full-length audiobooks from EPUB/text with multi-character AI voices, tuned for consumer GPUs.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

</div>

**AIbook Studio 0.2.0** · [Tutorial en español](docs/tutorial-studio-0.2.md) · [Ejemplos](examples/studio-0.2/) · [Pruebas de voz](docs/pruebas-studio-0.2.md) · [Cambios](CHANGELOG.md)

Turn books into audiobooks: upload an EPUB, let the LLM extract characters and assign voices, and generate hours of multi-voice audio with ZONOS3-Mini (default, lighter CPU-friendly backend) or Qwen3-TTS. Voice cloning, preset voices, voice design, async job queue, JWT auth and voice cache are built in.

## 🛠 Production fixes for consumer GPUs

Built on [bdim404/Qwen3-TTS-WebUI](https://github.com/bdim404/Qwen3-TTS-WebUI) (Apache 2.0, upstream discontinued), with fixes focused on **reliability on 6GB consumer GPUs**:

- 🔁 **Smart VRAM management** — auto-unload of the previous model when loading a new one; two 1.7B models (7GB) silently OOM on a 6GB GPU and hang generation forever. Now: load one → free the other, in the same call
- ✂️ **Long-text chunking** — sentence-based chunking (≤400 chars) + WAV concatenation: books of any length synthesize to completion instead of dying mid-job
- ⏱ **Real generation telemetry** — per-job latency metrics and error surfacing (a failed job is reported, not silently stuck)

## 🎚 AIbook Studio (editor de audio por texto)

[![AIbook Studio 0.2: guion, generación y comparación de tomas](docs/screenshots/studio-0.2/02-guion.png)](docs/guia-visual-studio-0.2.md)

[Recorre Studio en 14 capturas anotadas](docs/guia-visual-studio-0.2.md) con el ejemplo [La última señal](examples/studio-0.2/faro.json). En el [tutorial](docs/tutorial-studio-0.2.md) puedes ver cómo comparar tomas, pausar la cola y exportar el libro.

<details>
<summary>Ver cómo se comparan dos interpretaciones</summary>

![Guion con dos tomas de la misma pregunta y controles separados para escuchar y elegir.](docs/screenshots/studio-0.2/03-tomas.png)

</details>

El guion es la vista principal. Permite editar frases, escuchar tomas, revisar voces y gestionar una cola de síntesis con pausa y reanudación. La línea de tiempo y el editor multipista están disponibles en **Mezcla**. Consulta la [guía de Studio](studio/README.md) para importar, generar y exportar.

```bash
git clone https://github.com/SCP-00/aibook.git
cd aibook

# 1) Estudio (Python + numpy, sin torch)
python -m venv .venv-studio
.venv-studio/Scripts/python.exe -m pip install -r studio/requirements.txt
.venv-studio/Scripts/python.exe studio/cli.py serve     # API :8787

# 2) ZONOS3-Mini local (:9931) — ver docs/guia-audiolibro-zonos.md

# 3) Frontend
cd qwen3-tts-frontend && npm install && npm run dev
```

Abre `http://127.0.0.1:5173/studio`. La primera vez carga un demo con 34 clips reales.

### Lanzador de escritorio (Windows)

`AIbook Studio.exe` es la aplicación de escritorio: abre el lanzador sin ventana negra y, si falla, muestra el error. Se genera con `scripts\build-launcher.ps1`, y `scripts\create-desktop-shortcut.ps1` crea el acceso directo **AIbook Studio** en el Escritorio con el logo `assets\aibook-logo.ico`.

En el Studio, el botón **Lector** abre el guion sincronizado con el audio: resalta la línea activa y muestra quién habla y su emoción. Los personajes pueden usar una voz clonada desde un WAV de referencia (`POST /api/projects/{id}/characters/{cid}/reference`).

También puedes usar doble clic en `scripts\ZONOS3-AIbook.cmd` o `scripts\AIbook-Studio.cmd`: enciende ZONOS3-Mini (si hay `start-zonos.ps1`), la API (:8787) y el frontend (:5173), espera a que respondan y abre `http://127.0.0.1:5173/studio` en el navegador. Los servidores quedan en segundo plano y los logs se guardan en `studio/data/logs/`.

Opciones de `scripts\launch-aibook.ps1`: `-NoZonos`, `-NoFrontend`, `-NoBrowser`, `-ApiPort`, `-WebPort` y `-Stop` (detiene API y frontend). Si `start-zonos.ps1` está en otra carpeta, define la variable `AIBOOK_ZONOS_SCRIPT`. Si el Studio está abierto y ZONOS3 aparece sin conexión, usa el botón **Encender ZONOS3** de la barra superior (o `python studio/cli.py start-zonos`).

- CLI: `python studio/cli.py --help`
- MCP: `python studio/cli.py mcp-config`
- Guía completa: [`studio/README.md`](studio/README.md)

## 🚀 Quick start (backend clásico)

```bash
# Backend
pip install -r qwen3-tts-backend/requirements.txt
uvicorn main:app --port 8000        # from qwen3-tts-backend/

# Frontend
cd qwen3-tts-frontend && npm install && npm run dev
```

**Models:** [Qwen3-TTS-12Hz](https://huggingface.co/Qwen) family — Base (voice clone), CustomVoice (preset speakers), VoiceDesign (voice from description). ~3.5GB each, loaded one at a time. The Studio uses ZONOS3-Mini by default (`studio/`).

Docker setup available in [`docker/`](docker/). Full upstream docs in [`docs/`](docs/).

## 🔁 Backend ZONOS3-Mini (opcional, más ligero)

Para GPUs de 6 GB o para reutilizar el servidor ZONOS3 local ya instalado (`/tts` en `127.0.0.1:9931`), el backend incluye `ZonosTTSBackend`:

```bash
# desde qwen3-tts-backend/
DEFAULT_BACKEND=zonos ZONOS_URL=http://127.0.0.1:9931 uvicorn main:app --port 8000
python tests_zonos_smoke.py   # requiere httpx; usa un servidor falso, sin GPU
```

- Voces por idioma y género (`Ximena_es_F_1`, `Rodrigo_es_M_1`, `Ethan_en_M_1`…).
- `voice-design` elige el preset por palabras clave de la descripción (`instruct`) y el idioma.
- `voice-clone` envía el audio de referencia en base64 (`speaker_ref_b64`).
- El servidor ZONOS3 debe estar arrancado aparte; este backend no carga sus pesos.

Verificado sin GPU: `tests_zonos_smoke.py` (3 peticiones contra servidor falso) → `ZONOS SMOKE OK`.

## 📜 License & credits

- Apache 2.0 (inherited) — original work by [bdim404](https://github.com/bdim404/Qwen3-TTS-WebUI)
- Built on [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) by the Qwen Team, Alibaba Cloud
