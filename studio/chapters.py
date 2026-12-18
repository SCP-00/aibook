"""Chapter detection and audiobook package export for AIbook Studio.

Independent module:
- detects chapters from explicit project chapters, clip.chapter fields or gaps
- writes chapters.json (Podcasting 2.0 style)
- exports M4B, full MP3 with ID3 chapters, per-chapter MP3 and fallback WAVs

ffmpeg is resolved from AIBOOK_FFMPEG, PATH or the imageio-ffmpeg package.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np

try:
    from . import audio_io, compliance as compliance_module, render as render_module
except ImportError:  # running as a script from studio/
    import audio_io
    import compliance as compliance_module
    import render as render_module


def find_ffmpeg() -> Optional[str]:
    env = os.getenv("AIBOOK_FFMPEG")
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    return None


def project_end(project: dict) -> float:
    clips = project.get("clips", [])
    ends = [float(c.get("start", 0)) + float(c.get("duration", 0)) for c in clips]
    return round(max(ends or [0.0]), 2)


def _finalize(chapters: list[dict], total: float) -> list[dict]:
    chapters = sorted(chapters, key=lambda item: float(item.get("start", 0)))
    cleaned: list[dict] = []
    for item in chapters:
        start = max(0.0, round(float(item.get("start", 0)), 2))
        if total and start >= total:
            continue
        title = str(item.get("title") or "").strip() or f"Capítulo {len(cleaned) + 1}"
        if cleaned and start <= cleaned[-1]["start"] + 0.05:
            cleaned[-1]["title"] = title
            continue
        cleaned.append({"title": title, "start": start})
    if not cleaned:
        cleaned.append({"title": "Capítulo 1", "start": 0.0})
    elif cleaned[0]["start"] > 0.05:
        cleaned.insert(0, {"title": "Introducción", "start": 0.0})

    result = []
    for index, item in enumerate(cleaned):
        end = cleaned[index + 1]["start"] if index + 1 < len(cleaned) else round(total, 2)
        start = float(item["start"])
        result.append({
            "index": index + 1,
            "title": item["title"],
            "start": start,
            "end": round(float(end), 2),
            "duration": round(max(0.0, float(end) - start), 2),
        })
    return result


def detect_chapters(project: dict, total_duration: Optional[float] = None,
                    gap_seconds: float = 2.0) -> list[dict]:
    """Return chapters with index, title, start, end and duration."""
    total = round(float(total_duration), 2) if total_duration is not None else project_end(project)

    explicit = project.get("chapters")
    if isinstance(explicit, list) and explicit:
        chapters = []
        for item in explicit:
            if not isinstance(item, dict):
                continue
            chapters.append({
                "title": item.get("title") or item.get("titulo") or "",
                "start": item.get("start", 0),
            })
        if chapters:
            return _finalize(chapters, total)

    clips = sorted(project.get("clips", []), key=lambda c: float(c.get("start", 0)))
    if any(str(clip.get("chapter") or "").strip() for clip in clips):
        groups: list[dict] = []
        seen: dict[str, dict] = {}
        for clip in clips:
            name = str(clip.get("chapter") or "").strip()
            if not name:
                continue
            if name not in seen:
                seen[name] = {"title": name, "start": float(clip.get("start", 0))}
                groups.append(seen[name])
        if groups:
            return _finalize(groups, total)

    voice_types = {"dialogue", "narration", "thought"}
    source = [
        clip for clip in clips
        if clip.get("type") in voice_types and str(clip.get("text") or "").strip()
    ] or clips
    if not source:
        return _finalize([{"title": "Capítulo 1", "start": 0.0}], total)

    starts = [0.0]
    previous_end: Optional[float] = None
    for clip in source:
        start = float(clip.get("start", 0))
        end = start + float(clip.get("duration", 0))
        if previous_end is not None and start - previous_end >= gap_seconds and start > starts[-1] + 0.5:
            starts.append(round(start, 2))
        previous_end = end if previous_end is None else max(previous_end, end)
    chapters = [{"title": f"Capítulo {i}", "start": start} for i, start in enumerate(starts, 1)]
    return _finalize(chapters, total)


def chapters_json(project_title: str, chapters: list[dict]) -> dict:
    return {
        "version": "1.2.0",
        "title": project_title,
        "chapters": [
            {
                "startTime": float(chapter["start"]),
                "endTime": float(chapter["end"]),
                "title": chapter["title"],
            }
            for chapter in chapters
        ],
    }


def _escape_metadata(value: str) -> str:
    text = str(value or "")
    for old, new in (("\\", "\\\\"), ("=", "\\="), (";", "\\;"), ("#", "\\#"), ("\n", "\\\n")):
        text = text.replace(old, new)
    return text


def chapters_metadata(project_title: str, chapters: list[dict], extra: Optional[dict] = None) -> str:
    lines = [";FFMETADATA1", f"title={_escape_metadata(project_title)}"]
    for key, value in (extra or {}).items():
        if key == "title" or not str(value or "").strip():
            continue
        lines.append(f"{key}={_escape_metadata(value)}")
    for chapter in chapters:
        lines.extend([
            "[CHAPTER]",
            "TIMEBASE=1/1000",
            f"START={int(round(float(chapter['start']) * 1000))}",
            f"END={int(round(float(chapter['end']) * 1000))}",
            f"title={_escape_metadata(chapter['title'])}",
        ])
    return "\n".join(lines) + "\n"


def _run_ffmpeg(ffmpeg: str, args: list[str]) -> tuple[bool, str]:
    result = subprocess.run(
        [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode == 0, (result.stderr or "").strip()


def _entry(path: Path, kind: str) -> dict:
    return {"name": path.name, "kind": kind, "size": path.stat().st_size}


def _metadata_args(tags: dict) -> list[str]:
    args: list[str] = []
    for key, value in tags.items():
        if str(value or "").strip():
            args.extend(["-metadata", f"{key}={value}"])
    return args


def export_package(project: dict, audio_dir: Path, output_dir: Path,
                   loudness_preset: str = "none", gap_seconds: float = 2.0) -> dict:
    """Render the project and write the chapter package to output_dir."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    mix, render_report = render_module.render_mix(project, audio_dir, loudness_preset)
    sr = audio_io.SR
    total = round(len(mix) / sr, 2)
    title = str(project.get("title") or "Audiolibro")
    chapters = detect_chapters(project, total, gap_seconds)
    prefix = str(project["id"])

    for pattern in (
        f"{prefix}_capitulo-*", f"{prefix}_audiobook.*", f"{prefix}_chapters.json",
        f"{prefix}_compliance.json", f"{prefix}_aviso-voz-sintetica.txt",
    ):
        for old in output_dir.glob(pattern):
            try:
                old.unlink()
            except OSError:
                pass

    files: list[dict] = []
    warnings: list[str] = []
    ffmpeg = find_ffmpeg()

    json_path = output_dir / f"{prefix}_chapters.json"
    json_path.write_text(
        json.dumps(chapters_json(title, chapters), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    files.append(_entry(json_path, "json"))

    compliance_doc = compliance_module.document(project, chapters, total)
    compliance_path = output_dir / f"{prefix}_compliance.json"
    compliance_path.write_text(
        json.dumps(compliance_doc, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    files.append(_entry(compliance_path, "json"))
    notice_text = compliance_module.notice_text(project, chapters, total)
    if notice_text:
        notice_path = output_dir / f"{prefix}_aviso-voz-sintetica.txt"
        notice_path.write_text(notice_text, encoding="utf-8")
        files.append(_entry(notice_path, "txt"))
    tags = compliance_module.tags(project, chapters, total)

    with tempfile.TemporaryDirectory(prefix="aibook_pkg_") as tmp_name:
        tmp = Path(tmp_name)
        mix_wav = tmp / "mix.wav"
        audio_io.write_wav(mix_wav, mix)

        if ffmpeg:
            meta_path = tmp / "chapters.ffmetadata"
            meta_path.write_text(chapters_metadata(title, chapters, tags), encoding="utf-8")

            m4b_path = output_dir / f"{prefix}_audiobook.m4b"
            ok, err = _run_ffmpeg(ffmpeg, [
                "-i", str(mix_wav), "-i", str(meta_path),
                "-map_metadata", "1", "-map", "0:a",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                "-f", "ipod", str(m4b_path),
            ])
            if ok and m4b_path.exists():
                files.append(_entry(m4b_path, "m4b"))
            else:
                warnings.append(f"No se pudo crear el M4B: {err[:200]}")

            mp3_path = output_dir / f"{prefix}_audiobook.mp3"
            ok, err = _run_ffmpeg(ffmpeg, [
                "-i", str(mix_wav), "-i", str(meta_path),
                "-map_metadata", "1", "-map", "0:a",
                "-c:a", "libmp3lame", "-b:a", "192k",
                "-id3v2_version", "3", str(mp3_path),
            ])
            if ok and mp3_path.exists():
                files.append(_entry(mp3_path, "mp3"))
            else:
                warnings.append(f"No se pudo crear el MP3 completo: {err[:200]}")

            for chapter in chapters:
                start = int(round(float(chapter["start"]) * sr))
                end = int(round(float(chapter["end"]) * sr))
                piece = mix[start:end]
                if len(piece) == 0:
                    continue
                chapter_wav = tmp / f"chapter_{chapter['index']:02d}.wav"
                audio_io.write_wav(chapter_wav, piece)
                chapter_mp3 = output_dir / f"{prefix}_capitulo-{chapter['index']:02d}.mp3"
                chapter_tags = {
                    **tags,
                    "title": chapter["title"],
                    "track": f"{chapter['index']}/{len(chapters)}",
                }
                ok, err = _run_ffmpeg(ffmpeg, [
                    "-i", str(chapter_wav),
                    "-c:a", "libmp3lame", "-b:a", "192k",
                    *_metadata_args(chapter_tags),
                    str(chapter_mp3),
                ])
                if ok and chapter_mp3.exists():
                    files.append(_entry(chapter_mp3, "mp3"))
                else:
                    warnings.append(f"No se pudo crear el MP3 del capítulo {chapter['index']}: {err[:160]}")
        else:
            warnings.append(
                "ffmpeg no está disponible; se exportaron WAV por capítulo en lugar de M4B y MP3."
            )
            for chapter in chapters:
                start = int(round(float(chapter["start"]) * sr))
                end = int(round(float(chapter["end"]) * sr))
                piece = mix[start:end]
                if len(piece) == 0:
                    continue
                chapter_wav = output_dir / f"{prefix}_capitulo-{chapter['index']:02d}.wav"
                audio_io.write_wav(chapter_wav, piece)
                files.append(_entry(chapter_wav, "wav"))

    return {
        "projectId": prefix,
        "title": title,
        "loudnessPreset": render_report.get("loudnessPreset"),
        "lufs": render_report.get("lufs"),
        "duration": total,
        "chapters": chapters,
        "files": files,
        "compliance": compliance_doc,
        "ffmpeg": ffmpeg is not None,
        "warnings": warnings,
    }
