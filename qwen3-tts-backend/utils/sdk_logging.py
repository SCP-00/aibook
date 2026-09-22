"""Conecta el logging estándar del backend al Logging SDK compartido de ALEX.

El backend usa `logging` de Python en todo el código (api/, core/). En lugar de
reemplazar cada llamada, este módulo registra un logging.Handler que duplica
cada record a `~/.local/share/alex/logs/qwen3-tts-audiobook.jsonl` en el
formato JSONL del SDK — así `./alex logs qwen3-tts-audiobook` funciona sin
migrar ninguna llamada existente.
"""

import logging
import sys
from pathlib import Path

_SHARED_DIR = Path(__file__).resolve().parent.parent.parent.parent / "shared"
if str(_SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(_SHARED_DIR))

try:
    from logging_sdk import get_handler
    _sdk = get_handler("qwen3-tts-audiobook")
    _HAVE_SDK = True
except Exception:
    _HAVE_SDK = False


class SdkLogHandler(logging.Handler):
    """logging.Handler que reenvía los records al SDK JSONL de ALEX."""

    def __init__(self):
        super().__init__(level=logging.DEBUG)  # no filtrar por nivel; el app define el nivel

    def emit(self, record: logging.LogRecord):
        if not _HAVE_SDK:
            return
        try:
            level = record.levelname.upper()
            if level not in ("DEBUG", "INFO", "WARN", "ERROR"):
                level = "INFO"
            event = f"backend.{record.name or 'app'}"
            extra = {}
            if record.exc_info:
                import traceback
                extra["traceback"] = "".join(traceback.format_exception(*record.exc_info))[:500]
            msg = record.getMessage()
            if level == "ERROR":
                _sdk.error(event, msg, **extra)
            elif level == "WARN":
                _sdk.warn(event, msg, **extra)
            else:
                _sdk.info(event, msg, **extra)
        except Exception:
            pass


def install_sdk_handler(logger: logging.Logger | None = None):
    """Registra el handler en el root logger (o el logger dado)."""
    if not _HAVE_SDK:
        return
    target = logger or logging.getLogger()
    # Evitar duplicados si se llama dos veces
    if not any(isinstance(h, SdkLogHandler) for h in target.handlers):
        target.addHandler(SdkLogHandler())
