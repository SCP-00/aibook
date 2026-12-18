"""Single-process, resumable generation queue for Studio."""
import asyncio
import json
import time

from fastapi import HTTPException


class WorkList:
    def __init__(self, folder, validate, write, load, generate):
        self.folder = folder
        self.validate = validate
        self.write = write
        self.load = load
        self.generate = generate
        self.workers = {}
        self.states = {}

    def path(self, pid):
        return self.folder / f"queue-{self.validate(pid)}.json"

    def get(self, pid):
        if pid not in self.states:
            path = self.path(pid)
            state = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
            if state.get("remaining"):
                state.update(status="paused", active=None)
            self.states[pid] = state
        return self.states[pid]

    async def run(self, pid, state):
        try:
            while state["remaining"] and state["status"] == "running":
                cid = state["remaining"][0]
                state["active"] = cid
                start = time.monotonic()
                try:
                    line = next((c for c in self.load(pid)["clips"] if c["id"] == cid), None)
                    if not line or line.get("locked") or not str(line.get("text") or "").strip():
                        state["skipped"] += 1
                    else:
                        result = await self.generate(pid, cid)
                        if result["status"] == "ready":
                            state["done"] += 1
                            state["elapsed"] += time.monotonic() - start
                        else:
                            state["errors"][cid] = result.get("error") or "Sin audio"
                except Exception as exc:
                    state["errors"][cid] = str(getattr(exc, "detail", exc))
                state["remaining"].pop(0)
                state["active"] = None
                self.write(self.path(pid), state)
        finally:
            state.update(active=None, status="paused" if state["remaining"] else "finished")
            self.workers.pop(pid, None)
            self.write(self.path(pid), state)

    def control(self, pid, action, ids=None):
        project = self.load(pid)
        state = self.get(pid)
        if action == "pause" and pid in self.workers:
            state["status"] = "pausing"
        elif pid in self.workers:
            raise HTTPException(409, "La generación sigue en curso")
        elif action == "clear":
            state.clear()
        elif action in ("start", "resume", "retry"):
            if action != "resume":
                if state.get("remaining"):
                    raise HTTPException(409, "Reanuda o descarta primero la cola en pausa")
                if action == "retry":
                    ids = list(state.get("errors", {}))
                valid = {c["id"] for c in project["clips"]}
                if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in valid for i in ids):
                    raise HTTPException(400, "Selecciona líneas del proyecto")
                ids = list(dict.fromkeys(ids))
                state.update(remaining=ids, total=len(ids), done=0, skipped=0, errors={}, elapsed=0)
            if not state.get("remaining"):
                raise HTTPException(400, "No hay líneas pendientes")
            state.update(status="running", active=None)
            self.write(self.path(pid), state)
            self.workers[pid] = asyncio.create_task(self.run(pid, state))
        else:
            raise HTTPException(400, "Operación de cola inválida")
        self.write(self.path(pid), state)
        return state
