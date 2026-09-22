#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════
#  Qwen3-TTS Audiobook — Setup autónomo
#  Generación de audiolibros completos (chunking + unión de audio)
#  Backend: FastAPI (:8000) · Frontend: Vite + React (:5173)
#  Uso:  ./setup.sh [--check]
# ═══════════════════════════════════════════════════════════════
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
green() { echo "  ✅ $1"; }; info() { echo "  ℹ️  $1"; }; warn() { echo "  ⚠️  $1"; }
BACK="$ROOT/qwen3-tts-backend"; FRONT="$ROOT/qwen3-tts-frontend"

if [ "${1:-}" = "--check" ]; then
    echo "═══ Diagnóstico Qwen3-TTS Audiobook ═══"
    [ -d "$BACK/.venv" ] && green "venv backend presente" || warn "venv backend ausente → ./setup.sh"
    "$BACK/.venv/bin/python" -c "import fastapi, torch" >/dev/null 2>&1 && green "deps backend OK" || warn "deps backend incompletas → ./setup.sh"
    [ -d "$FRONT/node_modules" ] && green "frontend instalado" || warn "frontend sin node_modules → ./setup.sh"
    curl -s -m 2 http://127.0.0.1:8000/docs >/dev/null 2>&1 && green "backend activo :8000" || info "backend no activo (run.sh lo arranca)"
    exit 0
fi

echo "╔══════════════════════════════════════════════╗"
echo "║  Qwen3-TTS Audiobook — Setup                 ║"
echo "╚══════════════════════════════════════════════╝"
if [ ! -d "$BACK/.venv" ]; then
    info "Creando .venv del backend..."
    python3 -m venv "$BACK/.venv"
fi
PY="$BACK/.venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip
info "Instalando backend (torch + fastapi — puede tardar)..."
"$PY" -m pip install --quiet -r "$BACK/requirements.txt"
green "Backend instalado"
if command -v npm >/dev/null 2>&1; then
    info "Instalando frontend (npm)..."
    (cd "$FRONT" && npm install --silent) && green "Frontend instalado"
else
    warn "npm no está instalado — la web del frontend no podrá ejecutarse."
    info "  Instala Node.js: https://nodejs.org (LTS)"
fi
info "El modelo Qwen3-TTS se descarga de HuggingFace al primer uso."
echo ""
green "Setup completo. Lanza la app con:  ./run.sh"
echo "    Frontend:  http://localhost:5173   ·   API docs:  http://localhost:8000/docs"
