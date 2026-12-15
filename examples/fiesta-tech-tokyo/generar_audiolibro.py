#!/usr/bin/env python3
"""Generador de audiolibros con ZONOS3-Mini (llama.cpp, /tts local).

Lee un guion JSON (personajes + líneas + fondo) y produce:
  - salida/audiolibro.wav      (mezcla final, 44.1 kHz mono 16-bit)
  - salida/fondo_japones.wav   (pista de fondo aislada)
  - salida/segmentos/NN_*.wav  (una línea por archivo, reutilizable)
  - salida/guion_tiempos.md    (inicio/fin de cada línea)
  - salida/guion.srt           (subtítulos con el texto de cada línea)

Requisitos:
  - Servidor ZONOS3 arrancado (por defecto http://127.0.0.1:9931)
  - Python 3.10+ con requests y numpy

Uso:
  python generar_audiolibro.py --guion fiesta-tech-tokyo.json --salida salida
  python generar_audiolibro.py --guion ... --salida ... --no-cache
"""
import argparse
import hashlib
import json
import os
import sys
import time
import wave
from pathlib import Path

import numpy as np
import requests

SR = 44100
SILENCIO_ENTRE_LINEAS = 0.35
VOLUMEN_PENSAMIENTO = 0.72
SPEED_PENSAMIENTO = 0.90
PAUSA_PENSAMIENTO = 0.22


def leer_wav(path):
    with wave.open(str(path), "rb") as wf:
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != SR:
            raise ValueError(
                f"{path}: se esperaba WAV mono 16-bit {SR} Hz, "
                f"llegó {wf.getnchannels()}ch {wf.getsampwidth()*8}bit {wf.getframerate()}Hz"
            )
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def escribir_wav(path, audio_float):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(audio_float, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def sintetizar(texto, personaje, url, cache_dir, usar_cache):
    clave = hashlib.sha1(
        f"{personaje['voz']}|{personaje['lang']}|{personaje.get('speed', 1.0)}|{texto}".encode("utf-8")
    ).hexdigest()[:12]
    archivo = cache_dir / f"{clave}.wav"
    if usar_cache and archivo.exists() and archivo.stat().st_size > 200:
        return leer_wav(archivo)

    payload = {
        "input": texto,
        "lang": personaje["lang"],
        "voice": personaje["voz"],
        "seed": 42,
        "speed": float(personaje.get("speed", 1.0)),
    }
    for intento in range(3):
        try:
            r = requests.post(url, json=payload, timeout=240)
            r.raise_for_status()
            if len(r.content) < 200:
                raise RuntimeError("respuesta demasiado corta")
            archivo.write_bytes(r.content)
            try:
                return leer_wav(archivo)
            except Exception:
                archivo.unlink(missing_ok=True)
                raise
        except Exception as exc:
            if intento == 2:
                raise RuntimeError(f"ZONOS3 falló para {personaje['voz']}: {exc}") from exc
            time.sleep(2 * (intento + 1))
    raise RuntimeError("inalcanzable")


def srt_tiempo(seg):
    ms = int(round(seg * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser(description="Generador de audiolibros ZONOS3")
    ap.add_argument("--guion", required=True, help="JSON del guion")
    ap.add_argument("--salida", default="salida", help="Carpeta de salida")
    ap.add_argument("--url", default=os.getenv("ZONOS_URL", "http://127.0.0.1:9931").rstrip("/") + "/tts")
    ap.add_argument("--no-cache", action="store_true", help="Regenerar todos los segmentos")
    ap.add_argument("--silencioso", action="store_true")
    args = ap.parse_args()

    guion = json.loads(Path(args.guion).read_text(encoding="utf-8"))
    personajes = guion["personajes"]
    salida = Path(args.salida)
    seg_dir = salida / "segmentos"
    seg_dir.mkdir(parents=True, exist_ok=True)

    # 1) Generar cada línea
    piezas = []
    for i, linea in enumerate(guion["lineas"], 1):
        tipo = linea.get("tipo", "dialogo")
        pj = personajes[linea["personaje"]]
        texto = linea["texto"]
        if tipo == "pensamiento":
            pj_eff = dict(pj, speed=float(pj.get("speed", 1.0)) * SPEED_PENSAMIENTO)
        else:
            pj_eff = pj

        if not args.silencioso:
            print(f"[{i:02d}/{len(guion['lineas'])}] {tipo:11s} {pj['nombre']:12s} ...", flush=True)
        audio = sintetizar(texto, pj_eff, args.url, seg_dir, not args.no_cache)
        gain = float(pj.get("gain", 1.0))
        if tipo == "pensamiento":
            gain *= VOLUMEN_PENSAMIENTO
        piezas.append({
            "linea": i, "tipo": tipo, "personaje": pj["nombre"], "texto": texto,
            "audio": audio * gain, "gain": gain,
        })

    # 2) Fondo japonés (se genera aparte para poder mezclarlo por debajo)
    pista_fondo = []
    for j, f in enumerate(guion.get("fondo", []), 1):
        pj = personajes[f["personaje"]]
        if not args.silencioso:
            print(f"[fondo {j}/{len(guion.get('fondo', []))}] {pj['nombre']} ...", flush=True)
        audio = sintetizar(f["texto"], pj, args.url, seg_dir, not args.no_cache)
        pista_fondo.append({
            "audio": audio * float(pj.get("gain", 0.15)),
            "posicion": float(f.get("posicion", 0.0)),
            "gain": float(pj.get("gain", 0.15)),
        })

    # 3) Montar la línea de tiempo de la historia
    partes = [np.zeros(int(0.4 * SR), dtype=np.float32)]
    cursor = 0.4
    tiempos = []
    for idx, pz in enumerate(piezas):
        dur = len(pz["audio"]) / SR
        inicio = cursor
        partes.append(pz["audio"])
        cursor += dur
        fin = cursor
        # pausa según tipo y cambio de hablante
        if pz["tipo"] == "pensamiento":
            pausa = PAUSA_PENSAMIENTO
        elif idx + 1 < len(piezas) and piezas[idx + 1]["personaje"] == pz["personaje"]:
            pausa = SILENCIO_ENTRE_LINEAS
        else:
            pausa = float(guion.get("pausa_cambio_voz", 0.5))
        partes.append(np.zeros(int(pausa * SR), dtype=np.float32))
        cursor += pausa
        tiempos.append((inicio, fin, pz))

    historia = np.concatenate(partes)
    duracion = len(historia) / SR

    # 4) Mezclar fondo en los puntos indicados (0.0 = inicio, 1.0 = final)
    fondo_track = np.zeros_like(historia)
    for f in pista_fondo:
        offset = int(min(max(f["posicion"], 0.0), 1.0) * duracion * SR)
        fin = min(offset + len(f["audio"]), len(fondo_track))
        fondo_track[offset:fin] += f["audio"][: fin - offset]
    mezcla = np.clip(historia + fondo_track, -1.0, 1.0)

    # 5) Escribir salidas
    escribir_wav(salida / "audiolibro.wav", mezcla)
    escribir_wav(salida / "fondo_japones.wav", fondo_track)

    with open(salida / "guion_tiempos.md", "w", encoding="utf-8") as md:
        md.write(f"# {guion['titulo']}\n\nDuración total: {duracion:.1f} s\n\n")
        md.write("| # | Inicio | Fin | Tipo | Personaje | Texto |\n|---|---|---|---|---|---|\n")
        for k, (ini, fin, pz) in enumerate(tiempos, 1):
            texto = pz["texto"].replace("|", "\\|")
            md.write(f"| {k} | {ini:6.2f}s | {fin:6.2f}s | {pz['tipo']} | {pz['personaje']} | {texto} |\n")
        md.write("\n## Fondo\n\n")
        for k, f in enumerate(pista_fondo, 1):
            md.write(f"- Fondo {k}: empieza en {f['posicion']*duracion:.2f}s (ganancia {f['gain']})\n")

    with open(salida / "guion.srt", "w", encoding="utf-8") as srt:
        for k, (ini, fin, pz) in enumerate(tiempos, 1):
            etiqueta = pz["personaje"].upper()
            if pz["tipo"] == "pensamiento":
                etiqueta += " (piensa)"
            srt.write(f"{k}\n{srt_tiempo(ini)} --> {srt_tiempo(fin)}\n{etiqueta}: {pz['texto']}\n\n")

    print(f"\nOK -> {salida / 'audiolibro.wav'}  ({duracion:.1f} s, {len(piezas)} líneas, fondo x{len(pista_fondo)})")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
