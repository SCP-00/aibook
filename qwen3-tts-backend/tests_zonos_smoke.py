"""Smoke check offline del backend ZONOS (sin servidor real).

Ejecuta una petición contra un servidor HTTP falso que imita /tts y
verifica que ZonosTTSBackend devuelve WAV y elige la voz esperada.
Requiere httpx (está en requirements.txt). Uso:
    python tests_zonos_smoke.py
"""
import asyncio
import io
import json
import struct
import sys
import threading
import types
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer

try:
    import websockets  # noqa: F401  (import obligatorio de tts_service.py)
except ImportError:
    sys.modules["websockets"] = types.ModuleType("websockets")

from core.tts_service import ZonosTTSBackend


def _tiny_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(44100)
        wf.writeframes(struct.pack("<h", 0) * 2205)
    return buf.getvalue()


WAV = _tiny_wav()
CAPTURED = []


class FakeZonos(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length))
        CAPTURED.append(payload)
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(WAV)))
        self.end_headers()
        self.wfile.write(WAV)

    def log_message(self, *args):
        pass


async def run():
    srv = HTTPServer(("127.0.0.1", 0), FakeZonos)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    backend = ZonosTTSBackend(base_url=f"http://127.0.0.1:{port}")

    health = await backend.health_check()
    assert health["available"] is True, health

    audio, sr = await backend.generate_custom_voice({
        "text": "Hola mundo", "language": "es", "speaker": "Male",
    })
    assert audio == WAV and sr == 44100
    assert CAPTURED[-1]["voice"].startswith("Rodrigo"), CAPTURED[-1]

    audio, _ = await backend.generate_voice_design({
        "text": "Había una vez", "language": "en",
        "instruct": "deep male narrator, calm", "seed": 7,
    })
    assert CAPTURED[-1]["voice"] == "Ethan_en_M_1", CAPTURED[-1]
    assert CAPTURED[-1]["seed"] == 7

    audio, _ = await backend.generate_voice_clone(
        {"text": "Prueba", "language": "es", "ref_text": "hola"},
        ref_audio_bytes=b"RIFFfake",
    )
    last = CAPTURED[-1]
    assert "speaker_ref_b64" in last and "voice" not in last, last

    srv.shutdown()
    print("ZONOS SMOKE OK", len(CAPTURED), "requests")


if __name__ == "__main__":
    asyncio.run(run())
