"""Take history per line for AIbook Studio.

Keeps every generated or saved version of a clip's audio. A take stores its own
WAV copy and the clip fields needed to restore it (trims, volume, fades, voice,
language, attitude, speed, seed). One take per clip is active (fixed).

Storage:
- one JSON per project in the takes directory: {projectId, clips: {clipId: {activeId, takes}}}
- WAV copies in the audio directory: {project_id}_take_{take_id}.wav

The module does not touch the API: server.py calls TakeStore and writes the
project JSON.
"""
from __future__ import annotations

if __package__:
    from .history import atomic_json
else:
    from history import atomic_json

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

TAKE_FIELDS = (
    "sourceDuration", "trimStart", "trimEnd", "duration",
    "volume", "fadeIn", "fadeOut", "voice", "language", "attitude", "speed", "seed",
    "spokenText", "audioSignature", "levelReport", "referenceId",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_project_id(project_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", project_id or ""):
        raise ValueError("ID de proyecto inválido")
    return project_id


class TakeStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, project_id: str) -> Path:
        return self.root / f"{safe_project_id(project_id)}.json"

    def load(self, project_id: str) -> dict:
        path = self._path(project_id)
        if not path.exists():
            return {"projectId": project_id, "clips": {}}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("Historial de tomas ilegible. Se conserva el original.") from exc
        if not isinstance(data, dict) or not isinstance(data.get("clips"), dict):
            raise ValueError("Historial de tomas inválido")
        # Older builds copied the WAV, then accidentally pointed the entry
        # back at the mutable clip. Resolve the copy by its original take ID.
        for entry in data["clips"].values():
            for take in entry.get("takes", []):
                tid = take.get("id", "")
                if not re.fullmatch(r"take_[0-9a-f]+", tid):
                    continue
                name = f"{project_id}_take_{tid}.wav"
                if take.get("audio") != name:
                    if (self.root.parent / "audio" / name).is_file():
                        take["legacyAudio"] = take.get("audio")
                        take["audio"] = name
                        take.pop("unverified", None)
                    else:
                        take["unverified"] = True
        data["projectId"] = project_id
        return data

    def _save(self, project_id: str, data: dict) -> None:
        path = self._path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(path, data)

    def list(self, project_id: str, clip_id: str) -> dict:
        data = self.load(project_id)
        entry = data["clips"].get(clip_id) or {"activeId": None, "takes": []}
        return {
            "projectId": project_id,
            "clipId": clip_id,
            "activeTakeId": entry.get("activeId"),
            "takes": entry.get("takes", []),
        }

    def snapshot(
        self,
        project_id: str,
        clip_id: str,
        clip: dict,
        audio_dir: Path,
        label: str = "",
        source: str = "manual",
        make_active: bool = False,
    ) -> Optional[dict]:
        """Copy the clip's current audio (if it exists) into a new take."""
        filename = clip.get("audio")
        if not filename:
            return None
        source_path = Path(audio_dir) / filename
        if not source_path.exists():
            return None
        data = self.load(project_id)
        entry = data["clips"].setdefault(clip_id, {"activeId": None, "takes": []})
        take_id = f"take_{uuid.uuid4().hex[:8]}"
        take_file = f"{safe_project_id(project_id)}_take_{take_id}.wav"
        target = Path(audio_dir) / take_file
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = source_path.read_bytes()
        with target.open("xb") as stream:
            stream.write(raw)
        number = len(entry["takes"]) + 1
        take = {
            "id": take_id,
            "clipId": clip_id,
            "audio": take_file,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "label": str(label or "").strip() or f"Toma {number}",
            "source": source,
            "createdAt": now_iso(),
            "status": clip.get("status") or "ready",
            "text": str(clip.get("text") or ""),
        }
        for field in TAKE_FIELDS:
            take[field] = clip.get(field)
        take["peaks"] = clip.get("peaks") or []
        entry["takes"].append(take)
        if make_active:
            entry["activeId"] = take_id
        self._save(project_id, data)
        return take

    def set_active(self, project_id: str, clip_id: str, take_id: str) -> Optional[dict]:
        data = self.load(project_id)
        entry = data["clips"].get(clip_id)
        if not entry:
            return None
        take = next((item for item in entry.get("takes", []) if item.get("id") == take_id), None)
        if not take:
            return None
        entry["activeId"] = take_id
        self._save(project_id, data)
        return take

    def active_id(self, project_id: str, clip_id: str) -> Optional[str]:
        entry = self.load(project_id)["clips"].get(clip_id)
        return entry.get("activeId") if entry else None

    def remove(self, project_id: str, clip_id: str, take_id: str) -> Optional[dict]:
        """Remove one take record and return it (caller deletes the file if unused)."""
        data = self.load(project_id)
        entry = data["clips"].get(clip_id)
        if not entry:
            return None
        takes = entry.get("takes", [])
        take = next((item for item in takes if item.get("id") == take_id), None)
        if not take:
            return None
        entry["takes"] = [item for item in takes if item.get("id") != take_id]
        if not entry["takes"]:
            data["clips"].pop(clip_id, None)
        self._save(project_id, data)
        return take

    def delete_clip(self, project_id: str, clip_id: str) -> list[str]:
        """Drop all takes of a clip and return their audio filenames."""
        data = self.load(project_id)
        entry = data["clips"].pop(clip_id, None)
        if not entry:
            return []
        self._save(project_id, data)
        return [str(item.get("audio")) for item in entry.get("takes", []) if item.get("audio")]

    def drop(self, project_id: str) -> list[str]:
        """Drop all takes of a project and return their audio filenames."""
        data = self.load(project_id)
        names = [
            str(item.get("audio"))
            for entry in data.get("clips", {}).values()
            for item in entry.get("takes", [])
            if item.get("audio")
        ]
        self._path(project_id).unlink(missing_ok=True)
        return names


def clip_fields_from_take(take: dict) -> dict:
    """Fields to copy back into the clip when a take is activated."""
    skip = {"audio", "peaks", "sourceDuration", "trimStart", "trimEnd", "duration"}
    fields = {
        field: take.get(field)
        for field in TAKE_FIELDS
        if field not in skip and take.get(field) is not None
    }
    fields["audio"] = take.get("audio")
    fields["peaks"] = take.get("peaks") or []
    source = max(0.05, float(take.get("sourceDuration") or take.get("duration") or 1.0))
    trim_start = max(0.0, float(take.get("trimStart") or 0.0))
    trim_end = max(0.0, float(take.get("trimEnd") or 0.0))
    if trim_start + trim_end > source - 0.05:
        trim_end = max(0.0, source - trim_start - 0.05)
    fields["sourceDuration"] = round(source, 3)
    fields["trimStart"] = round(trim_start, 3)
    fields["trimEnd"] = round(trim_end, 3)
    fields["duration"] = round(max(0.05, source - trim_start - trim_end), 3)
    return fields
