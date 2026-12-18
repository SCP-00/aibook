"""Runs in a temporary data directory without requiring a speech model."""
import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np
import loudness
from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory()
os.environ["STUDIO_DATA_DIR"] = temp.name
import server as api
from worklist import WorkList


class StudioTests(unittest.TestCase):
    def setUp(self):
        api.seed_demo()
        self.client = TestClient(api.app)
        self.project = api.load_project("demo-fiesta-tech")
        self.path = "/api/projects/demo-fiesta-tech"

    def test_validation(self):
        project = self.project
        self.assertEqual(api.render_module.issues(project, api.AUDIO_DIR), [])
        project["clips"] = project["clips"][:3]
        project["clips"][1]["audio"] = "missing.wav"
        with self.assertRaisesRegex(ValueError, "ausente"):
            api.render_module.render_mix(project, api.AUDIO_DIR)
        _, report = api.render_module.render_mix(project, api.AUDIO_DIR, draft=True)
        self.assertTrue(report["draft"])
        project["clips"][1].update(audio=None, status="idle")
        project["clips"][2]["status"] = "stale"
        self.assertEqual(len(api.render_module.issues(project, api.AUDIO_DIR)), 2)
        project["tracks"][0]["muted"] = True
        self.assertEqual(api.render_module.issues(project, api.AUDIO_DIR), [])

    def test_conflict(self):
        revision = self.project["revision"]
        result = self.client.put(self.path, json={"revision": revision, "title": "A"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(json.loads(result.headers["x-studio-revisions"])[self.project["id"]], result.json()["revision"])
        self.assertEqual(self.client.put(self.path, json={"revision": revision, "title": "B"}).status_code, 409)
        self.assertEqual(api.load_project(self.project["id"])["title"], "A")

    def test_split_and_undo(self):
        book = self.client.post("/api/projects", json={"title": "Split"}).json()
        path = "/api/projects/" + book["id"]
        line = self.project["clips"][0]
        line["audioSignature"] = api.rerender_module.clip_signature(line)
        self.client.put(path, json={"clips": [line]})
        result = self.client.post(path + "/clips/" + line["id"] + "/split", json={"at": 5})
        self.assertEqual(result.status_code, 201)
        self.assertEqual(self.client.get(path + "/issues").json(), [])
        self.assertEqual(len(self.client.post(path + "/undo").json()["clips"]), 1)
        self.assertEqual(len(self.client.post(path + "/redo").json()["clips"]), 2)

    def test_plain_import_and_draft(self):
        data = {"lineas": [{"texto": "El faro", "tipo": "narracion"}]}
        book = self.client.post("/api/projects/import-script", json=data).json()
        path = "/api/projects/" + book["id"]
        self.assertEqual(self.client.post(path + "/render", json={}).status_code, 400)
        self.assertEqual(self.client.post(path + "/package", json={}).status_code, 400)
        line = self.project["clips"][0]
        self.client.put(path, json={"clips": [line, *book["clips"]]})
        result = self.client.post(path + "/render", json={"draft": True}).json()
        self.assertTrue(result["draft"])
        self.assertEqual(len(result["issues"]), 1)
        self.assertNotIn("lastRender", self.client.get(path).json())

    def test_loudness_continuity(self):
        sr = 16000
        data = np.random.default_rng(42).normal(0, 0.05, 26 * sr).astype(np.float32)
        # Compare gated measurement to the previous single-FFT approach.
        filtered = loudness.k_weight(data, sr)
        block, step = int(sr * 0.4), int(sr * 0.1)
        windows = np.lib.stride_tricks.sliding_window_view(filtered, block)[::step]
        energy = np.mean(np.square(windows, dtype=np.float64), axis=1)
        expected = -0.691 + 10 * np.log10(energy.mean())
        self.assertAlmostEqual(loudness.integrated_loudness(data, sr), expected, delta=0.01)

    def test_take_roundtrip(self):
        import hashlib
        book = self.client.post("/api/projects/import-script", json={
            "lineas": [{"texto": "¿Estás seguro de eso?", "actitud": "preocupacion"}]}).json()
        pid = book["id"]
        cid = book["clips"][0]["id"]
        path = "/api/projects/" + pid + "/clips/" + cid
        async def fake(*args, **kwargs):
            idx = 1 if kwargs["json"]["speed"] == 0.92 else 2
            data = (api.SEED_DIR / f"audio/demo_line_{idx:02d}.wav").read_bytes()
            return httpx.Response(200, content=data, request=httpx.Request("POST", "http://localhost"))
        with patch.object(httpx.AsyncClient, "post", fake):
            self.client.post(path + "/generate").raise_for_status()
            self.client.patch(path, json={"attitude": "curiosidad"}).raise_for_status()
            self.client.post(path + "/generate").raise_for_status()
        a, b = self.client.get(path + "/takes").json()["takes"]
        for key in ("audio", "id", "sha256"):
            self.assertNotEqual(a[key], b[key])
        for t in (a, b):
            wav = (api.AUDIO_DIR / t["audio"]).read_bytes()
            self.assertEqual(t["sha256"], hashlib.sha256(wav).hexdigest())
            self.client.post(path + "/takes/" + t["id"] + "/activate").raise_for_status()
            self.assertEqual(api.load_project(pid)["clips"][0]["audio"], t["audio"])
        store = api.take_store
        record = store.load(pid)
        for take in record["clips"][cid]["takes"]:
            take["audio"] = "shared.wav"
        store._save(pid, record)
        self.assertEqual(store.list(pid, cid)["takes"][0]["audio"], a["audio"])
        (api.AUDIO_DIR / a["audio"]).unlink()
        self.assertTrue(store.list(pid, cid)["takes"][0]["unverified"])

    def test_voice_level_and_reference(self):
        x = np.sin(np.arange(api.SR) * 0.05).astype(np.float32) * 0.1
        x[1] = 1
        y, report = api.level_voice(x)
        self.assertLessEqual(report["peakDb"], -3)
        np.testing.assert_allclose(y, x * y[1], atol=1e-6)
        with self.assertRaises(ValueError):
            api.level_voice(np.zeros(api.SR))
        with self.assertRaises(api.HTTPException):
            api.resolve_reference({}, {"referenceAudio": "absent.wav"})

    def test_direction_offline(self):
        with patch.dict(os.environ, AIBOOK_OLLAMA_MODEL=""):
            result = self.client.post(self.path + "/direction", json={"clipId": self.project["clips"][0]["id"]})
            self.assertEqual(result.json()["source"], "Reglas locales")

    def test_synthesis(self):
        async def fake(*args, **kwargs):
            data = (api.SEED_DIR / "audio/demo_line_01.wav").read_bytes()
            return httpx.Response(200, content=data, request=httpx.Request("POST", "http://localhost"))
        with patch.object(httpx.AsyncClient, "post", fake):
            clip = self.project["clips"][0]
            result = self.client.post(self.path + "/clips/" + clip["id"] + "/generate").json()
            self.assertEqual(result["status"], "ready")
            self.assertNotEqual(result["audio"], clip["audio"])
            self.assertEqual(self.client.get(self.path + "/issues").json(), [])


class QueueTests(unittest.IsolatedAsyncioTestCase):
    async def test_resume(self):
        async def generate(pid, cid):
            await asyncio.sleep(0)
            return {"status": "ready" if cid == "a" else "error"}
        def load(pid):
            return {"clips": [dict(id=i, text=i, locked=i == "b") for i in "abc"]}
        def init():
            return WorkList(Path(temp.name), str, api.project_history_module.atomic_json, load, generate)
        queue = init()
        queue.control("test", "start", list("abc"))
        await asyncio.sleep(0)
        queue.control("test", "pause")
        await queue.workers["test"]
        queue = init()
        self.assertEqual(queue.get("test")["remaining"], ["b", "c"])
        queue.control("test", "resume")
        await queue.workers["test"]
        result = queue.get("test")
        self.assertEqual((result["done"], result["skipped"], list(result["errors"])), (1, 1, ["c"]))


if __name__ == "__main__":
    unittest.main()
