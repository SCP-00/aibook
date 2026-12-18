"""Revision history for AIbook Studio projects.

Each project keeps a small stack of full JSON snapshots in its own file.
This module is independent from FastAPI and the audio pipeline so other
modules can reuse it (CLI, MCP, tests).
"""
from __future__ import annotations

from uuid import uuid4
import copy
import json
from pathlib import Path
from typing import Optional

MAX_REVISIONS = 60


def atomic_json(path: Path, value: dict) -> None:
    temp = path.with_suffix(f".{uuid4().hex}.tmp")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _clean(project: dict) -> dict:
    """Remove volatile fields so identical states do not add revisions."""
    snapshot = copy.deepcopy(project)
    snapshot.pop("updatedAt", None)
    snapshot.pop("revision", None)
    return snapshot


class ProjectHistory:
    def __init__(self, folder: Path, max_revisions: int = MAX_REVISIONS):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.max_revisions = max_revisions

    def _path(self, project_id: str) -> Path:
        return self.folder / f"{project_id}.json"

    def _read(self, project_id: str) -> dict:
        path = self._path(project_id)
        if not path.exists():
            return {"items": [], "index": -1}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {"items": [], "index": -1}
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            return {"items": [], "index": -1}
        return data

    def _write(self, project_id: str, data: dict) -> None:
        atomic_json(self._path(project_id), data)

    def ensure(self, project: dict) -> None:
        """Create the initial snapshot when the project has no history yet."""
        project_id = project["id"]
        if self._path(project_id).exists():
            return
        self._write(project_id, {"items": [copy.deepcopy(project)], "index": 0})

    def record(self, project: dict) -> None:
        """Save a new revision after a project change."""
        project_id = project["id"]
        data = self._read(project_id)
        items = data.get("items", [])
        index = int(data.get("index", len(items) - 1))
        if not items:
            self._write(project_id, {"items": [copy.deepcopy(project)], "index": 0})
            return
        if not 0 <= index < len(items):
            index = len(items) - 1
        current = items[index]
        if _clean(current) == _clean(project):
            # Same content: refresh the snapshot without adding a revision.
            items[index] = copy.deepcopy(project)
            self._write(project_id, {"items": items, "index": index})
            return
        items = items[: index + 1]
        items.append(copy.deepcopy(project))
        if len(items) > self.max_revisions:
            items = items[len(items) - self.max_revisions:]
        self._write(project_id, {"items": items, "index": len(items) - 1})

    def undo(self, project_id: str) -> Optional[dict]:
        data = self._read(project_id)
        items = data.get("items", [])
        index = int(data.get("index", len(items) - 1))
        if not items or index <= 0:
            return None
        index -= 1
        data["items"] = items
        data["index"] = index
        self._write(project_id, data)
        return copy.deepcopy(items[index])

    def redo(self, project_id: str) -> Optional[dict]:
        data = self._read(project_id)
        items = data.get("items", [])
        index = int(data.get("index", len(items) - 1))
        if not items or index >= len(items) - 1:
            return None
        index += 1
        data["items"] = items
        data["index"] = index
        self._write(project_id, data)
        return copy.deepcopy(items[index])

    def status(self, project_id: str) -> dict:
        data = self._read(project_id)
        items = data.get("items", [])
        index = int(data.get("index", len(items) - 1))
        total = len(items)
        return {
            "canUndo": index > 0,
            "canRedo": 0 <= index < total - 1,
            "index": index,
            "total": total,
        }

    def drop(self, project_id: str) -> None:
        self._path(project_id).unlink(missing_ok=True)
