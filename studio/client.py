"""HTTP client shared by the AIbook CLI and MCP server."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional


class StudioError(RuntimeError):
    pass


class StudioClient:
    def __init__(self, base_url: Optional[str] = None, timeout: int = 300):
        self.base_url = (base_url or os.getenv("AIBOOK_STUDIO_URL") or "http://127.0.0.1:8787").rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, body: Any = None, raw: Optional[bytes] = None,
                 headers: Optional[dict] = None) -> Any:
        url = f"{self.base_url}{path}"
        data = None
        request_headers = dict(headers or {})
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        elif raw is not None:
            data = raw
            request_headers.setdefault("Content-Type", "application/octet-stream")
        request = urllib.request.Request(url, data=data, method=method, headers=request_headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = response.read()
                if not payload:
                    return None
                content_type = response.headers.get("Content-Type", "")
                if "application/json" in content_type:
                    return json.loads(payload.decode("utf-8"))
                return payload
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                detail = json.loads(detail).get("detail", detail)
            except Exception:
                pass
            raise StudioError(f"{exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise StudioError(f"No se pudo conectar con AIbook Studio en {self.base_url}: {exc.reason}") from exc

    # ── read ──────────────────────────────────────────────────────────────
    def health(self) -> dict:
        return self._request("GET", "/api/health")

    def meta(self) -> dict:
        return self._request("GET", "/api/meta")

    def voices(self) -> list[dict]:
        return self._request("GET", "/api/voices")

    def projects(self) -> list[dict]:
        return self._request("GET", "/api/projects")

    def project(self, project_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}")

    # ── projects ──────────────────────────────────────────────────────────
    def create_project(self, title: str, language: str = "es", description: str = "") -> dict:
        return self._request("POST", "/api/projects", {"title": title, "language": language, "description": description})

    def demo(self) -> dict:
        return self._request("POST", "/api/projects/demo", {})

    def update_project(self, project_id: str, project: dict) -> dict:
        return self._request("PUT", f"/api/projects/{project_id}", project)

    def delete_project(self, project_id: str) -> None:
        self._request("DELETE", f"/api/projects/{project_id}")

    def import_script(self, script: dict, title: Optional[str] = None) -> dict:
        return self._request("POST", "/api/projects/import-script", {"script": script, "title": title})

    def import_book(self, path: str, title: Optional[str] = None, language: Optional[str] = None,
                    preview: bool = False) -> dict:
        file_path = Path(path)
        query = urllib.parse.urlencode({
            "filename": file_path.name,
            **({} if title is None else {"title": title}),
            **({} if language is None else {"language": language}),
            **({} if not preview else {"preview": "true"}),
        })
        return self._request(
            "POST", f"/api/projects/import-book?{query}",
            raw=file_path.read_bytes(),
            headers={"Content-Type": "application/octet-stream"},
        )

    # ── characters ────────────────────────────────────────────────────────
    def add_character(self, project_id: str, **fields) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/characters", fields)

    def update_character(self, project_id: str, character_id: str, **fields) -> dict:
        return self._request("PATCH", f"/api/projects/{project_id}/characters/{character_id}", fields)

    def delete_character(self, project_id: str, character_id: str) -> None:
        self._request("DELETE", f"/api/projects/{project_id}/characters/{character_id}")

    # ── clips ─────────────────────────────────────────────────────────────
    def add_clip(self, project_id: str, **fields) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/clips", fields)

    def update_clip(self, project_id: str, clip_id: str, **fields) -> dict:
        return self._request("PATCH", f"/api/projects/{project_id}/clips/{clip_id}", fields)

    def delete_clip(self, project_id: str, clip_id: str) -> None:
        self._request("DELETE", f"/api/projects/{project_id}/clips/{clip_id}")

    def generate_clip(self, project_id: str, clip_id: str) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/clips/{clip_id}/generate", {})

    def generate_all(self, project_id: str, missing_only: bool = True, clip_ids: Optional[list[str]] = None) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/generate", {
            "missingOnly": missing_only,
            "clipIds": clip_ids,
        })

    # ── audio ─────────────────────────────────────────────────────────────
    def upload_audio(self, project_id: str, track_id: str, wav_path: str, start: float = 0.0,
                     name: Optional[str] = None) -> dict:
        path = Path(wav_path)
        query = urllib.parse.urlencode({
            "trackId": track_id,
            "start": start,
            "name": name or path.name,
        })
        return self._request("POST", f"/api/projects/{project_id}/audio?{query}", raw=path.read_bytes())

    def issues(self, project_id: str):
        return self._request("GET", f"/api/projects/{project_id}/issues")

    def queue(self, project_id: str, action: str = "status", clip_ids=None):
        path = f"/api/projects/{project_id}/queue"
        if action == "status":
            return self._request("GET", path)
        return self._request("POST", path, {"action": action, "clipIds": clip_ids})

    def direction(self, project_id: str, clip_id: str):
        return self._request("POST", f"/api/projects/{project_id}/direction", {"clipId": clip_id})

    def render(self, project_id: str, loudness: str = "none", draft: bool = False) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/render", {"loudness": loudness, "draft": draft})

    def preflight(self, project_id: str, loudness: str = "none") -> dict:
        return self._request("POST", f"/api/projects/{project_id}/preflight", {"loudness": loudness})

    # ── rerender and locks ────────────────────────────────────────────────
    def rerender(self, project_id: str, preview: bool = True, include_pending: bool = False,
                 clip_ids: Optional[list[str]] = None) -> dict:
        payload: dict[str, Any] = {"preview": bool(preview), "includePending": bool(include_pending)}
        if clip_ids:
            payload["clipIds"] = clip_ids
        return self._request("POST", f"/api/projects/{project_id}/rerender", payload)

    def set_clip_lock(self, project_id: str, clip_id: str, locked: bool) -> dict:
        return self.update_clip(project_id, clip_id, locked=bool(locked))

    # ── takes ─────────────────────────────────────────────────────────────
    def takes(self, project_id: str, clip_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/clips/{clip_id}/takes")

    def save_take(self, project_id: str, clip_id: str, label: Optional[str] = None) -> dict:
        payload: dict[str, Any] = {}
        if label:
            payload["label"] = label
        return self._request("POST", f"/api/projects/{project_id}/clips/{clip_id}/takes", payload)

    def activate_take(self, project_id: str, clip_id: str, take_id: str) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/clips/{clip_id}/takes/{take_id}/activate", {})

    def delete_take(self, project_id: str, clip_id: str, take_id: str) -> None:
        self._request("DELETE", f"/api/projects/{project_id}/clips/{clip_id}/takes/{take_id}")

    # ── QA text vs audio ──────────────────────────────────────────────────
    def qa(self, project_id: str, retry: bool = False, max_retries: int = 1,
           wer_threshold: Optional[float] = None, transcripts: Optional[dict] = None) -> dict:
        payload: dict[str, Any] = {"retry": bool(retry), "maxRetries": int(max_retries)}
        if wer_threshold is not None:
            payload["werThreshold"] = wer_threshold
        if transcripts:
            payload["transcripts"] = transcripts
        return self._request("POST", f"/api/projects/{project_id}/qa", payload)

    # ── ZONOS3 engine ─────────────────────────────────────────────────────
    def start_zonos(self) -> dict:
        return self._request("POST", "/api/zonos/start", {})

    # ── compliance ────────────────────────────────────────────────────────
    def compliance(self, project_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/compliance")

    def set_compliance(self, project_id: str, **settings) -> dict:
        payload = {key: value for key, value in settings.items() if value is not None}
        return self._request("PUT", f"/api/projects/{project_id}/compliance", payload)

    # ── pronunciation ─────────────────────────────────────────────────────
    def pronunciation(self, project_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/pronunciation")

    def set_pronunciation(self, project_id: str, dictionary: dict) -> dict:
        return self._request("PUT", f"/api/projects/{project_id}/pronunciation", {"dictionary": dictionary})

    def add_pronunciation_entry(self, project_id: str, kind: str, fields: dict) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/pronunciation/{kind}", fields)

    def update_pronunciation_entry(self, project_id: str, kind: str, entry_id: str, fields: dict) -> dict:
        return self._request("PATCH", f"/api/projects/{project_id}/pronunciation/{kind}/{entry_id}", fields)

    def delete_pronunciation_entry(self, project_id: str, kind: str, entry_id: str) -> None:
        self._request("DELETE", f"/api/projects/{project_id}/pronunciation/{kind}/{entry_id}")

    def preview_pronunciation(self, project_id: str, text: Optional[str] = None,
                              language: Optional[str] = None) -> dict:
        payload: dict[str, Any] = {}
        if text is not None:
            payload["text"] = text
        if language:
            payload["language"] = language
        return self._request("POST", f"/api/projects/{project_id}/pronunciation/preview", payload)

    def export_lexicon(self, project_id: str, fmt: str = "json") -> str:
        data = self._request("GET", f"/api/projects/{project_id}/pronunciation/export?format={fmt}")
        return data.decode("utf-8") if isinstance(data, (bytes, bytearray)) else str(data)

    def import_lexicon(self, project_id: str, path: str, merge: bool = False) -> dict:
        content = Path(path).read_text(encoding="utf-8")
        query = "?merge=true" if merge else ""
        return self._request(
            "POST", f"/api/projects/{project_id}/pronunciation/import{query}",
            raw=content.encode("utf-8"), headers={"Content-Type": "text/plain; charset=utf-8"},
        )

    # ── ducking ───────────────────────────────────────────────────────────
    def ducking(self, project_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/ducking")

    def set_ducking(self, project_id: str, **settings) -> dict:
        payload = {key: value for key, value in settings.items() if value is not None}
        return self._request("PUT", f"/api/projects/{project_id}/ducking", payload)

    # ── chapters and package ──────────────────────────────────────────────
    def chapters(self, project_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/chapters")

    def package(self, project_id: str, loudness: str = "none") -> dict:
        return self._request("POST", f"/api/projects/{project_id}/package", {"loudness": loudness})

    def subtitles(self, project_id: str, fmt: str = "srt") -> str:
        data = self._request("GET", f"/api/projects/{project_id}/subtitles?format={fmt}")
        return data.decode("utf-8") if isinstance(data, (bytes, bytearray)) else str(data)

    def split_clip(self, project_id: str, clip_id: str, at: float) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/clips/{clip_id}/split", {"at": at})

    def transfer_clip(self, project_id: str, clip_id: str, target_project_id: str,
                      mode: str = "move", start: Optional[float] = None) -> dict:
        payload: dict[str, Any] = {"targetProjectId": target_project_id, "mode": mode}
        if start is not None:
            payload["start"] = start
        return self._request("POST", f"/api/projects/{project_id}/clips/{clip_id}/transfer", payload)

    # ── history ───────────────────────────────────────────────────────────
    def history(self, project_id: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/history")

    def undo(self, project_id: str) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/undo", {})

    def redo(self, project_id: str) -> dict:
        return self._request("POST", f"/api/projects/{project_id}/redo", {})

    def download(self, url: str, output: str) -> Path:
        if url.startswith("/"):
            url = f"{self.base_url}{url}"
        with urllib.request.urlopen(url, timeout=self.timeout) as response:
            data = response.read()
        target = Path(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target


def resolve_character(project: dict, value: Optional[str]) -> Optional[dict]:
    if not value:
        return None
    needle = str(value).strip().lower()
    for character in project.get("characters", []):
        if character.get("id") == value or str(character.get("name", "")).lower() == needle:
            return character
    return None
