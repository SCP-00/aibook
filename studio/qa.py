"""QA of text against generated audio for AIbook Studio.

Independent module:
- word_error_rate(reference, hypothesis): Levenshtein WER over normalized words
- speech stats per clip: active speech time, silence, ratio against expected time
- flags clips as skipped, truncated, missing, error or mismatch (WER)
- qa_project(...) returns a report with issues and per-clip scores

Retries and best-take selection live in the API layer (server.py) using
generate_clip plus evaluate_clip. Run standalone on a WAV:

    python studio/qa.py clip.wav "texto de referencia"
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path
from typing import Optional

import numpy as np

try:
    from . import audio_io
except ImportError:  # running as a script from studio/
    import audio_io

DEFAULT_WER_THRESHOLD = 0.15
DEFAULT_WORDS_PER_SECOND = 2.6
DURATION_TOLERANCE = 0.35
SPEECH_TYPES = {"dialogue", "narration", "thought"}
STATUS_LABELS = {
    "ok": "Bien",
    "skipped": "Saltada",
    "truncated": "Truncada",
    "missing": "Sin audio",
    "error": "Error",
    "mismatch": "No coincide (WER)",
}


def normalize_tokens(text: str) -> list[str]:
    value = unicodedata.normalize("NFKD", str(text or "").lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.findall(r"[a-z0-9]+", value)


def word_error_rate(reference: str, hypothesis: str) -> dict:
    """Return WER and edit counts between reference text and transcript hypothesis."""
    ref = normalize_tokens(reference)
    hyp = normalize_tokens(hypothesis)
    rows, cols = len(ref), len(hyp)
    if rows == 0:
        return {
            "wer": 0.0 if cols == 0 else 1.0,
            "substitutions": 0,
            "deletions": 0,
            "insertions": cols,
            "referenceWords": 0,
            "hypothesisWords": cols,
        }
    # dp[i][j] = (cost, subs, dels, ins)
    dp = [[(0, 0, 0, 0)] * (cols + 1) for _ in range(rows + 1)]
    for i in range(1, rows + 1):
        dp[i][0] = (i, 0, i, 0)
    for j in range(1, cols + 1):
        dp[0][j] = (j, 0, 0, j)
    for i in range(1, rows + 1):
        for j in range(1, cols + 1):
            if ref[i - 1] == hyp[j - 1]:
                best = dp[i - 1][j - 1]
            else:
                cost, s, d, ins = dp[i - 1][j - 1]
                best = (cost + 1, s + 1, d, ins)
            cost, s, d, ins = dp[i - 1][j]
            cand = (cost + 1, s, d + 1, ins)
            if cand[0] < best[0]:
                best = cand
            cost, s, d, ins = dp[i][j - 1]
            cand = (cost + 1, s, d, ins + 1)
            if cand[0] < best[0]:
                best = cand
            dp[i][j] = best
    cost, subs, dels, ins = dp[rows][cols]
    return {
        "wer": round(cost / rows, 4),
        "substitutions": subs,
        "deletions": dels,
        "insertions": ins,
        "referenceWords": rows,
        "hypothesisWords": cols,
    }


def expected_seconds(text: str, words_per_second: float = DEFAULT_WORDS_PER_SECOND) -> float:
    words = len(normalize_tokens(text))
    if words == 0:
        return 0.0
    wps = max(0.5, float(words_per_second or DEFAULT_WORDS_PER_SECOND))
    return round(max(0.4, words / wps), 2)


def speech_stats(data: np.ndarray, sr: int, window_seconds: float = 0.02) -> dict:
    """Measure active speech time and silence edges with RMS windows."""
    total = len(data) / float(sr) if sr else 0.0
    if len(data) == 0 or sr <= 0:
        return {
            "seconds": round(total, 3),
            "speechSeconds": 0.0,
            "activeRatio": 0.0,
            "leadingSilence": round(total, 3),
            "trailingSilence": 0.0,
        }
    size = max(1, int(sr * window_seconds))
    count = int(np.ceil(len(data) / size))
    padded = np.zeros(count * size, dtype=np.float32)
    padded[: len(data)] = data
    frames = padded.reshape(count, size)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    peak = float(np.max(rms))
    threshold = max(peak * 0.06, 10 ** (-48 / 20))
    voiced = rms > threshold
    voiced_count = int(np.sum(voiced))
    speech_seconds = voiced_count * size / float(sr)
    indices = np.flatnonzero(voiced)
    leading = float(indices[0] * size / sr) if len(indices) else total
    trailing = float((count - 1 - indices[-1]) * size / sr) if len(indices) else 0.0
    return {
        "seconds": round(total, 3),
        "speechSeconds": round(min(speech_seconds, total), 3),
        "activeRatio": round(min(1.0, speech_seconds / total), 4) if total else 0.0,
        "leadingSilence": round(max(0.0, leading), 3),
        "trailingSilence": round(max(0.0, trailing), 3),
    }


def evaluate_clip(
    clip: dict,
    audio_dir: Path,
    transcript: Optional[str] = None,
    wer_threshold: float = DEFAULT_WER_THRESHOLD,
    words_per_second: float = DEFAULT_WORDS_PER_SECOND,
) -> dict:
    """Evaluate one clip: returns status, reason, score and metrics."""
    text = str(clip.get("text") or "").strip()
    reference = str(clip.get("spokenText") or text).strip()
    expected = expected_seconds(reference, words_per_second)
    result = {
        "clipId": clip.get("id"),
        "text": text[:160],
        "type": clip.get("type"),
        "audio": clip.get("audio"),
        "status": "ok",
        "reason": "",
        "score": 0.0,
        "expectedDuration": expected,
        "actualDuration": 0.0,
        "speechSeconds": 0.0,
        "activeRatio": 0.0,
        "leadingSilence": 0.0,
        "trailingSilence": 0.0,
        "wer": None,
        "werDetail": None,
    }

    if clip.get("status") == "error":
        result.update({"status": "error", "reason": str(clip.get("error") or "Error de generación")})
        return result
    filename = clip.get("audio")
    path = (audio_dir / filename) if filename else None
    if not filename or path is None or not path.exists():
        result.update({"status": "missing", "reason": "El clip no tiene audio generado"})
        return result

    try:
        data, sr = audio_io.read_wav(path)
    except Exception as exc:
        result.update({"status": "error", "reason": f"No se pudo leer el audio: {exc}"})
        return result

    stats = speech_stats(data, sr)
    result.update({
        "actualDuration": stats["seconds"],
        "speechSeconds": stats["speechSeconds"],
        "activeRatio": stats["activeRatio"],
        "leadingSilence": stats["leadingSilence"],
        "trailingSilence": stats["trailingSilence"],
    })
    speech = float(stats["speechSeconds"])
    ratio = (speech / expected) if expected > 0 else 0.0
    result["speechRatio"] = round(ratio, 3)

    wer_value: Optional[float] = None
    if transcript is not None and reference:
        detail = word_error_rate(reference, transcript)
        result["wer"] = detail["wer"]
        result["werDetail"] = detail
        wer_value = detail["wer"]

    if expected <= 0:
        result.update({"status": "skipped", "reason": "El clip no tiene texto"})
        return result
    if max(0.0, float(wer_threshold)) < (wer_value if wer_value is not None else 0.0):
        result.update({
            "status": "mismatch",
            "reason": f"WER {wer_value:.2f} supera el máximo {float(wer_threshold):.2f}",
        })
    elif ratio <= 0.2 or speech <= 0.3:
        result.update({
            "status": "skipped",
            "reason": f"Voz apenas audible: {speech:.1f} s para un texto de ~{expected:.1f} s",
        })
    elif ratio < 1.0 - DURATION_TOLERANCE:
        result.update({
            "status": "truncated",
            "reason": f"Voz de {speech:.1f} s para un texto de ~{expected:.1f} s",
        })

    if wer_value is not None:
        closeness = 1.0 - max(0.0, min(1.0, wer_value))
    else:
        top = max(speech, expected, 0.001)
        closeness = min(speech, expected) / top
    if result["status"] in ("missing", "error"):
        closeness = 0.0
    result["score"] = round(max(0.0, min(1.0, closeness)), 4)
    return result


def target_clips(project: dict) -> list[dict]:
    clips = []
    for clip in project.get("clips", []):
        if clip.get("type") not in SPEECH_TYPES:
            continue
        if not str(clip.get("text") or "").strip():
            continue
        clips.append(clip)
    clips.sort(key=lambda item: float(item.get("start", 0)))
    return clips


def qa_project(
    project: dict,
    audio_dir: Path,
    transcripts: Optional[dict] = None,
    wer_threshold: float = DEFAULT_WER_THRESHOLD,
    words_per_second: float = DEFAULT_WORDS_PER_SECOND,
) -> dict:
    """Check every voice clip of a project against its text.

    transcripts: optional {clip_id: transcript_text} to compute WER.
    """
    audio_dir = Path(audio_dir)
    transcripts = transcripts if isinstance(transcripts, dict) else {}
    results: list[dict] = []
    for clip in target_clips(project):
        transcript = transcripts.get(clip.get("id"))
        if transcript is None:
            transcript = clip.get("transcript")
        results.append(evaluate_clip(clip, audio_dir, transcript, wer_threshold, words_per_second))

    issues = [item for item in results if item["status"] != "ok"]
    counts: dict[str, int] = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "projectId": project.get("id"),
        "passed": len(issues) == 0,
        "checked": len(results),
        "okCount": counts.get("ok", 0),
        "issueCount": len(issues),
        "counts": counts,
        "werThreshold": round(float(wer_threshold), 3),
        "werChecked": sum(1 for item in results if item.get("wer") is not None),
        "issues": issues,
        "clips": results,
    }


def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python studio/qa.py archivo.wav [texto de referencia]")
        raise SystemExit(2)
    path = Path(sys.argv[1])
    reference = sys.argv[2] if len(sys.argv) > 2 else None
    data, sr = audio_io.read_wav(path)
    stats = speech_stats(data, sr)
    clip = {"id": path.stem, "type": "dialogue", "text": reference or path.stem, "audio": path.name, "status": "ready"}
    result = evaluate_clip(clip, path.parent, transcript=reference)
    print(f"{path.name}: {result['status']} · voz {stats['speechSeconds']:.2f} s de {stats['seconds']:.2f} s "
          f"({stats['activeRatio'] * 100:.0f}% activo)")
    if reference:
        print(f"WER: {result['wer']:.4f} ({result['werDetail']})")
    else:
        print("Sin texto de referencia: solo se midió voz y silencios.")


if __name__ == "__main__":
    main()
