"""Optional end-to-end check against an already running local ZONOS3 instance."""
import argparse
import asyncio
import os
import tempfile
from pathlib import Path


async def main(port):
    with tempfile.TemporaryDirectory() as root:
        os.environ["STUDIO_DATA_DIR"] = root
        import server
        server.ZONOS_URL = f"http://127.0.0.1:{port}"
        project = await server.import_script({"script": {
            "titulo": "El faro", "personajes": {"voz": {"nombre": "Narradora", "voz": "Ximena_es_F_1", "lang": "es"}},
            "lineas": [{"personaje": "voz", "tipo": "narracion", "texto": t}
                       for t in ["Esa noche vi el faro.", "Había una luz en la distancia."]],
        }})
        pid = project["id"]
        ids = [c["id"] for c in project["clips"]]
        state = server.queue.control(pid, "start", ids)
        await asyncio.sleep(0)
        server.queue.control(pid, "pause")
        await server.queue.workers[pid]
        print(state, flush=True)
        assert state["status"] == "paused" and state["done"] == 1
        server.queue.control(pid, "resume")
        await server.queue.workers[pid]
        print(state, flush=True)
        assert state["done"] == 2 and not await server.export_issues(pid)
        result = await server.render_project(pid, {})
        print("WAV", result["size"], result["duration"], result["peakDb"], flush=True)
        assert result["size"] > 1000 and result["peakDb"] > -80
        manifest = await server.project_package(pid, {})
        print([x["name"] for x in manifest["files"]])
        for ext in ("mp3", "m4b"):
            assert any(p.stat().st_size > 500 for p in Path(root).rglob("*." + ext))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9931)
    asyncio.run(main(parser.parse_args().port))
