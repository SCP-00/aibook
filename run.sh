#!/usr/bin/env bash
# Qwen3-TTS Audiobook — Ejecutar (asume ./setup.sh ya ejecutado)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACK="$ROOT/qwen3-tts-backend"; FRONT="$ROOT/qwen3-tts-frontend"
if [ ! -d "$BACK/.venv" ]; then
    echo "⚙️  Primera ejecución — preparando el entorno (setup.sh)..."
    bash "$ROOT/setup.sh"
fi
cleanup() { kill $BACK_PID 2>/dev/null; }
trap cleanup EXIT INT TERM
echo "⏳ Iniciando backend FastAPI :8000..."
(cd "$BACK" && nohup ./.venv/bin/python main.py > /tmp/qwen-audiobook-backend.log 2>&1) &
BACK_PID=$!
for i in $(seq 1 30); do
    curl -s -m 2 http://127.0.0.1:8000/docs >/dev/null 2>&1 && break
    sleep 1
done
curl -s -m 2 http://127.0.0.1:8000/docs >/dev/null 2>&1 \
    && echo "✅ Backend listo → http://localhost:8000/docs" \
    || { echo "❌ Backend no respondió — revisa /tmp/qwen-audiobook-backend.log"; exit 1; }
if [ -d "$FRONT/node_modules" ] && command -v npm >/dev/null 2>&1; then
    echo "🚀 Frontend → http://localhost:5173  (Ctrl+C detiene ambos)"
    cd "$FRONT" && exec npx vite --host
else
    echo "🚀 (sin frontend local — usa la API en http://localhost:8000/docs)"
    wait $BACK_PID
fi
