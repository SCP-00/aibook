"""Emisión directa de eventos del Logging SDK de ALEX con métricas de latencia.

A diferencia de utils/sdk_logging.py (que duplica el logging estándar vía
logging.Handler), este módulo escribe eventos con `duration_ms` y campos
estructurados (job_id, backend, chars, status...) directamente al JSONL,
para poder medir latencias de síntesis y de endpoints de jobs/tts.

Uso:
    from utils.sdk_events import sdk_event
    sdk_event("tts.synthesize", "Síntesis custom-voice completada",
              duration_ms=1234, job_id=5, backend="local", chars=120)
"""

import sys
import time
from pathlib import Path

_SHARED_DIR = Path(__file__).resolve().parent.parent.parent.parent / "shared"
if str(_SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(_SHARED_DIR))

_APP_NAME = "qwen3-tts-audiobook"
_handler = None


def _get_handler():
    """Lazy singleton del handler del SDK (mismo nombre que usa main.py)."""
    global _handler
    if _handler is None:
        try:
            from logging_sdk import get_handler
            _handler = get_handler(_APP_NAME)
        except Exception:
            _handler = False
    return _handler or None


def sdk_event(event: str, message: str, level: str = "info",
              duration_ms: int | None = None, **data):
    """Emite un evento al JSONL del SDK con duración y campos estructurados."""
    h = _get_handler()
    if h is None:
        return
    try:
        kwargs = dict(data)
        if duration_ms is not None:
            kwargs["duration_ms"] = int(duration_ms)
        if level == "error":
            h.error(event, message, **kwargs)
        elif level == "warn":
            h.warn(event, message, **kwargs)
        else:
            h.info(event, message, **kwargs)
    except Exception:
        pass


class timer:
    """Context manager que mide la duración y emite el evento al salir.

    Uso:
        with timer("tts.synthesize", "Síntesis completada", job_id=5):
            audio = await backend.generate_custom_voice(data)
    Emite el evento con duration_ms y `ok=True/False` + error si hubo excepción.
    """

    def __init__(self, event: str, message: str, level: str = "info", **data):
        self.event = event
        self.message = message
        self.level = level
        self.data = data
        self.t0 = None

    def __enter__(self):
        self.t0 = time.time()
        return self

    def __exit__(self, exc_type, exc, tb):
        duration_ms = int((time.time() - self.t0) * 1000)
        data = dict(self.data)
        data["ok"] = exc_type is None
        if exc_type is not None:
            data["error"] = str(exc)[:200]
        sdk_event(self.event, self.message,
                  level="error" if exc_type is not None else self.level,
                  duration_ms=duration_ms, **data)
        return False  # no tragar la excepción
