<div align="center">

# 📚 AIbook — Audiobook Studio

**Full-length audiobooks from EPUB/text with multi-character AI voices — fork with production fixes for consumer GPUs.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

</div>

Turn books into audiobooks: upload an EPUB, let the LLM extract characters and assign voices, and generate hours of multi-voice audio with ZONOS3-Mini (default, lighter CPU-friendly backend) or Qwen3-TTS. Voice cloning, preset voices, voice design, async job queue, JWT auth and voice cache are built in.

## 🛠 What this fork adds

This is a maintained fork of [bdim404/Qwen3-TTS-WebUI](https://github.com/bdim404/Qwen3-TTS-WebUI) (Apache 2.0, upstream discontinued) focused on **reliability on 6GB consumer GPUs**:

- 🔁 **Smart VRAM management** — auto-unload of the previous model when loading a new one; two 1.7B models (7GB) silently OOM on a 6GB GPU and hang generation forever. Now: load one → free the other, in the same call
- ✂️ **Long-text chunking** — sentence-based chunking (≤400 chars) + WAV concatenation: books of any length synthesize to completion instead of dying mid-job
- ⏱ **Real generation telemetry** — per-job latency metrics and error surfacing (a failed job is reported, not silently stuck)

## 🚀 Quick start

```bash
git clone https://github.com/SCP-00/aibook.git
cd aibook

# Backend
pip install -r qwen3-tts-backend/requirements.txt
uvicorn main:app --port 8000        # from qwen3-tts-backend/

# Frontend
cd qwen3-tts-frontend && npm install && npm run dev
```

**Models:** [Qwen3-TTS-12Hz](https://huggingface.co/Qwen) family — Base (voice clone), CustomVoice (preset speakers), VoiceDesign (voice from description). ~3.5GB each, loaded one at a time.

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
