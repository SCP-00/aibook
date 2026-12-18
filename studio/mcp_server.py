#!/usr/bin/env python3
"""AIbook Studio MCP server (stdio, JSON-RPC 2.0).

The server exposes the studio to agents: voices, projects, dialogue lines,
voice/language/attitude, generation, background audio and final render.

Add to an MCP client:
    {
      "mcpServers": {
        "aibook-studio": {
          "command": "python",
          "args": ["studio/mcp_server.py"],
          "env": {"AIBOOK_STUDIO_URL": "http://127.0.0.1:8787"}
        }
      }
    }
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from client import StudioClient, StudioError, resolve_character

client = StudioClient()
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {"name": "export_issues", "description": "Comprueba el audio antes de exportar.",
     "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"}}, "required": ["project_id"]}},
    {"name": "suggest_direction", "description": "Sugiere interpretación sin modificar la línea.",
     "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"}, "clip_id": {"type": "string"}},
                     "required": ["project_id", "clip_id"]}},
    {"name": "generation_queue", "description": "Consulta y controla la cola. start requiere clip_ids.",
     "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"},
                     "action": {"enum": ["status", "start", "pause", "resume", "retry", "clear"]},
                     "clip_ids": {"type": "array", "items": {"type": "string"}}}, "required": ["project_id", "action"]}},
    {
        "name": "list_voices",
        "description": "Lista las voces ZONOS3 disponibles con idioma, género y estilo.",
        "inputSchema": {"type": "object", "properties": {"language": {"type": "string"}}},
    },
    {
        "name": "list_projects",
        "description": "Lista los proyectos de AIbook Studio.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_project",
        "description": "Devuelve un proyecto completo: personajes, pistas y clips con tiempos.",
        "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"}}, "required": ["project_id"]},
    },
    {
        "name": "get_timeline",
        "description": "Devuelve la línea de tiempo compacta: inicio, fin, personaje, actitud, estado y texto.",
        "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"}}, "required": ["project_id"]},
    },
    {
        "name": "create_project",
        "description": "Crea un proyecto vacío con pistas de diálogo, ambiente, música y efectos.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "language": {"type": "string", "default": "es"},
                "description": {"type": "string"},
            },
            "required": ["title"],
        },
    },
    {
        "name": "import_script",
        "description": "Importa un guion JSON (personajes, lineas, fondo) y crea el proyecto con tiempos estimados.",
        "inputSchema": {
            "type": "object",
            "properties": {"script": {"type": "object"}, "title": {"type": "string"}},
            "required": ["script"],
        },
    },
    {
        "name": "import_book",
        "description": "Importa un archivo EPUB o DOCX: detecta capítulos y personajes, propone elenco con voces ZONOS y crea el proyecto. Con preview=true solo devuelve el análisis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Ruta local al archivo .epub o .docx"},
                "title": {"type": "string"},
                "language": {"type": "string"},
                "preview": {"type": "boolean", "default": False},
            },
            "required": ["path"],
        },
    },
    {
        "name": "add_character",
        "description": "Añade un personaje con voz, idioma, actitud y velocidad.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "name": {"type": "string"},
                "voice": {"type": "string"},
                "language": {"type": "string", "default": "es"},
                "attitude": {"type": "string", "default": "neutral"},
                "speed": {"type": "number", "default": 1.0},
                "color": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": ["project_id", "name", "voice"],
        },
    },
    {
        "name": "update_character",
        "description": "Cambia nombre, voz, idioma, actitud, velocidad o color de un personaje.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "character_id": {"type": "string"},
                "name": {"type": "string"},
                "voice": {"type": "string"},
                "language": {"type": "string"},
                "attitude": {"type": "string"},
                "speed": {"type": "number"},
                "color": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": ["project_id", "character_id"],
        },
    },
    {
        "name": "add_line",
        "description": "Añade una línea de diálogo con personaje, texto, inicio, actitud, idioma y volumen.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "text": {"type": "string"},
                "character": {"type": "string", "description": "Nombre o ID del personaje"},
                "start": {"type": "number", "description": "Segundo de inicio; si falta, se añade al final"},
                "voice": {"type": "string"},
                "language": {"type": "string"},
                "attitude": {"type": "string", "default": "neutral"},
                "speed": {"type": "number", "default": 1.0},
                "volume": {"type": "number", "default": 1.0},
                "track_id": {"type": "string", "default": "track_voice"},
                "type": {"type": "string", "default": "dialogue"},
            },
            "required": ["project_id", "text"],
        },
    },
    {
        "name": "update_line",
        "description": "Edita texto, tiempos, recorte, voz, idioma, actitud, velocidad o volumen de un clip.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "text": {"type": "string"},
                "start": {"type": "number"},
                "trim_start": {"type": "number"},
                "trim_end": {"type": "number"},
                "voice": {"type": "string"},
                "language": {"type": "string"},
                "attitude": {"type": "string"},
                "speed": {"type": "number"},
                "volume": {"type": "number"},
            },
            "required": ["project_id", "clip_id"],
        },
    },
    {
        "name": "delete_line",
        "description": "Elimina un clip de la línea de tiempo.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}, "clip_id": {"type": "string"}},
            "required": ["project_id", "clip_id"],
        },
    },
    {
        "name": "generate_line",
        "description": "Genera el audio de un clip con ZONOS3-Mini.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}, "clip_id": {"type": "string"}},
            "required": ["project_id", "clip_id"],
        },
    },
    {
        "name": "generate_all",
        "description": "Genera todos los clips pendientes del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}, "missing_only": {"type": "boolean", "default": True}},
            "required": ["project_id"],
        },
    },
    {
        "name": "set_background",
        "description": "Sube un WAV local como fondo (ambiente o música) en un segundo concreto.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "audio_file": {"type": "string", "description": "Ruta local al WAV"},
                "start": {"type": "number", "default": 0},
                "volume": {"type": "number"},
                "name": {"type": "string"},
                "track_id": {"type": "string"},
            },
            "required": ["project_id", "audio_file"],
        },
    },
    {
        "name": "configure_ducking",
        "description": "Configura el ducking de música bajo la voz: baja la música cuando hay diálogo. Sin campos, devuelve la configuración actual.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "enabled": {"type": "boolean"},
                "amount_db": {"type": "number", "description": "Cuánto baja la música en dB (de -36 a 0)"},
                "attack_ms": {"type": "number"},
                "release_ms": {"type": "number"},
                "threshold_db": {"type": "number"},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "start_zonos",
        "description": "Enciende el servidor local ZONOS3-Mini si no está activo (Windows).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_compliance",
        "description": "Muestra la configuración de voz sintética y cumplimiento: aviso, tipo de voz, autor, metadatos y revisión.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}},
            "required": ["project_id"],
        },
    },
    {
        "name": "configure_compliance",
        "description": "Configura la etiqueta de voz sintética y los metadatos de exportación: aviso, tipo de voz, autor, editorial, derechos y contacto. Sin campos, devuelve la configuración actual.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "enabled": {"type": "boolean"},
                "voice_type": {"type": "string", "enum": ["synthetic", "cloned"]},
                "disclosure": {"type": "string"},
                "author": {"type": "string"},
                "publisher": {"type": "string"},
                "rights": {"type": "string"},
                "contact": {"type": "string"},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "list_pronunciation",
        "description": "Muestra el diccionario de pronunciación del proyecto: reglas, alias y fonemas.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}},
            "required": ["project_id"],
        },
    },
    {
        "name": "add_pronunciation_entry",
        "description": "Añade una regla (find/replace), un alias (term/alias) o un fonema (word/phonemes) al diccionario del proyecto. Se aplica antes de generar el audio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["rules", "aliases", "phonemes"]},
                "find": {"type": "string"},
                "replace": {"type": "string"},
                "term": {"type": "string"},
                "alias": {"type": "string"},
                "word": {"type": "string"},
                "phonemes": {"type": "string", "description": "Fonemas IPA, ej. ˈaɪ.bʊk"},
                "match_case": {"type": "boolean", "default": False},
                "whole_word": {"type": "boolean", "default": True},
                "language": {"type": "string"},
            },
            "required": ["project_id", "kind"],
        },
    },
    {
        "name": "update_pronunciation_entry",
        "description": "Edita una entrada existente del diccionario de pronunciación.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["rules", "aliases", "phonemes"]},
                "entry_id": {"type": "string"},
                "find": {"type": "string"},
                "replace": {"type": "string"},
                "term": {"type": "string"},
                "alias": {"type": "string"},
                "word": {"type": "string"},
                "phonemes": {"type": "string"},
                "match_case": {"type": "boolean"},
                "whole_word": {"type": "boolean"},
                "enabled": {"type": "boolean"},
                "language": {"type": "string"},
            },
            "required": ["project_id", "kind", "entry_id"],
        },
    },
    {
        "name": "delete_pronunciation_entry",
        "description": "Elimina una entrada del diccionario de pronunciación.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["rules", "aliases", "phonemes"]},
                "entry_id": {"type": "string"},
            },
            "required": ["project_id", "kind", "entry_id"],
        },
    },
    {
        "name": "preview_pronunciation",
        "description": "Muestra cómo quedará el texto antes del TTS. Con text revisa un texto; sin text lista los clips que cambian.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "text": {"type": "string"},
                "language": {"type": "string"},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "export_lexicon",
        "description": "Exporta el diccionario como lexicón JSON o PLS (XML). Devuelve el texto o lo guarda en output_path.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "format": {"type": "string", "enum": ["json", "pls"], "default": "json"},
                "output_path": {"type": "string"},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "import_lexicon",
        "description": "Importa un lexicón JSON o PLS desde un archivo local al diccionario del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "path": {"type": "string", "description": "Ruta local al archivo .json o .pls"},
                "merge": {"type": "boolean", "default": False},
            },
            "required": ["project_id", "path"],
        },
    },
    {
        "name": "preview_rerender",
        "description": "Muestra qué líneas cambiadas se regenerarían, cuáles están bloqueadas y el costo estimado.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "include_pending": {"type": "boolean", "default": False},
                "clip_ids": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "rerender_changed",
        "description": "Regenera solo las líneas cambiadas (o sin audio si include_pending=true). Salta los clips bloqueados.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "include_pending": {"type": "boolean", "default": False},
                "clip_ids": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "set_clip_lock",
        "description": "Bloquea o desbloquea un clip para proteger su audio de cambios y regeneraciones.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "locked": {"type": "boolean", "default": True},
            },
            "required": ["project_id", "clip_id"],
        },
    },
    {
        "name": "list_takes",
        "description": "Lista las tomas guardadas de un clip (audio, voz, duración, fecha) e indica la activa.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}, "clip_id": {"type": "string"}},
            "required": ["project_id", "clip_id"],
        },
    },
    {
        "name": "save_take",
        "description": "Guarda el audio actual del clip como una toma nueva.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "label": {"type": "string"},
            },
            "required": ["project_id", "clip_id"],
        },
    },
    {
        "name": "use_take",
        "description": "Fija una toma como audio activo del clip.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "take_id": {"type": "string"},
            },
            "required": ["project_id", "clip_id", "take_id"],
        },
    },
    {
        "name": "delete_take",
        "description": "Elimina una toma no activa del clip.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "take_id": {"type": "string"},
            },
            "required": ["project_id", "clip_id", "take_id"],
        },
    },
    {
        "name": "qa_project",
        "description": "Revisa los clips de voz contra su texto: detecta audio saltado, truncado o sin audio, y calcula WER si se dan transcripciones. Con retry=true regenera las tomas malas y guarda la mejor.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "retry": {"type": "boolean", "default": False},
                "max_retries": {"type": "integer", "default": 1, "description": "Intentos por clip (1 a 3)"},
                "wer_threshold": {"type": "number", "default": 0.15},
                "transcripts": {
                    "type": "object",
                    "description": "Mapa opcional clip_id -> texto transcrito para calcular WER",
                },
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "render_project",
        "description": "Mezcla el proyecto a WAV. Si se da output_path, guarda el archivo local. loudness normaliza la sonoridad. Aplica el ducking guardado en el proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "draft": {"type": "boolean", "default": False},
                "output_path": {"type": "string"},
                "loudness": {
                    "type": "string",
                    "enum": ["none", "podcast-stereo", "podcast-mono", "audiobook-acx"],
                    "default": "none",
                },
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "list_chapters",
        "description": "Lista los capítulos detectados del proyecto con inicio, fin y título.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}},
            "required": ["project_id"],
        },
    },
    {
        "name": "export_package",
        "description": "Exporta el paquete de audiolibro: chapters.json, M4B, MP3 y MP3 por capítulo.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "loudness": {
                    "type": "string",
                    "enum": ["none", "podcast-stereo", "podcast-mono", "audiobook-acx"],
                    "default": "none",
                },
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "preflight_project",
        "description": "Revisa la mezcla del proyecto contra los requisitos ACX antes de exportar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "loudness": {
                    "type": "string",
                    "enum": ["none", "podcast-stereo", "podcast-mono", "audiobook-acx"],
                    "default": "none",
                },
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "export_subtitles",
        "description": "Exporta los diálogos a subtítulos SRT o VTT. Devuelve el texto o lo guarda en output_path.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "format": {"type": "string", "enum": ["srt", "vtt"], "default": "srt"},
                "output_path": {"type": "string"},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "split_line",
        "description": "Divide un clip en dos en un segundo absoluto de la línea de tiempo.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "at": {"type": "number", "description": "Segundo absoluto de la línea de tiempo"},
            },
            "required": ["project_id", "clip_id", "at"],
        },
    },
    {
        "name": "move_line",
        "description": "Mueve o copia un clip (con su audio) a otro proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clip_id": {"type": "string"},
                "target_project_id": {"type": "string"},
                "mode": {"type": "string", "enum": ["move", "copy"], "default": "move"},
                "start": {"type": "number"},
            },
            "required": ["project_id", "clip_id", "target_project_id"],
        },
    },
    {
        "name": "get_history",
        "description": "Indica si el proyecto puede deshacer o rehacer cambios.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}},
            "required": ["project_id"],
        },
    },
    {
        "name": "undo_change",
        "description": "Deshace el último cambio del proyecto y devuelve el proyecto restaurado.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}},
            "required": ["project_id"],
        },
    },
    {
        "name": "redo_change",
        "description": "Rehace el último cambio deshecho y devuelve el proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_id": {"type": "string"}},
            "required": ["project_id"],
        },
    },
]


def tool_result(value: Any, is_error: bool = False) -> dict:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def call_tool(name: str, args: dict) -> dict:
    if name == "list_voices":
        voices = client.voices()
        if args.get("language"):
            voices = [v for v in voices if v.get("language") == args["language"]]
        return tool_result(voices)
    if name == "list_projects":
        return tool_result(client.projects())
    if name == "export_issues":
        return tool_result(client.issues(args["project_id"]))
    if name == "generation_queue":
        return tool_result(client.queue(args["project_id"], args["action"], args.get("clip_ids")))
    if name == "suggest_direction":
        return tool_result(client.direction(args["project_id"], args["clip_id"]))
    if name == "get_project":
        return tool_result(client.project(args["project_id"]))
    if name == "get_timeline":
        project = client.project(args["project_id"])
        characters = {c["id"]: c for c in project.get("characters", [])}
        timeline = []
        for clip in sorted(project.get("clips", []), key=lambda c: c.get("start", 0)):
            character = characters.get(clip.get("characterId"), {})
            timeline.append({
                "clip_id": clip["id"],
                "start": clip.get("start"),
                "end": round(clip.get("start", 0) + clip.get("duration", 0), 2),
                "type": clip.get("type"),
                "character": character.get("name"),
                "voice": clip.get("voice"),
                "language": clip.get("language"),
                "attitude": clip.get("attitude"),
                "status": clip.get("status"),
                "text": clip.get("text"),
            })
        return tool_result({"project": project.get("title"), "id": project.get("id"), "timeline": timeline})
    if name == "create_project":
        return tool_result(client.create_project(args["title"], args.get("language", "es"), args.get("description", "")))
    if name == "import_script":
        return tool_result(client.import_script(args["script"], args.get("title")))
    if name == "import_book":
        return tool_result(client.import_book(
            args["path"], args.get("title"), args.get("language"), bool(args.get("preview", False)),
        ))
    if name == "add_character":
        fields = {key: args[key] for key in ("name", "voice", "language", "attitude", "speed", "color", "notes") if key in args}
        return tool_result(client.add_character(args["project_id"], **fields))
    if name == "update_character":
        fields = {key: args[key] for key in ("name", "voice", "language", "attitude", "speed", "color", "notes") if key in args}
        return tool_result(client.update_character(args["project_id"], args["character_id"], **fields))
    if name == "add_line":
        project = client.project(args["project_id"])
        character = resolve_character(project, args.get("character"))
        if args.get("character") and not character:
            return tool_result(f"No existe el personaje '{args['character']}'", True)
        fields = {
            "text": args["text"],
            "trackId": args.get("track_id", "track_voice"),
            "characterId": character["id"] if character else None,
            "start": args.get("start"),
            "attitude": args.get("attitude", "neutral"),
            "speed": args.get("speed", 1.0),
            "volume": args.get("volume", 1.0),
            "type": args.get("type", "dialogue"),
        }
        if args.get("voice"):
            fields["voice"] = args["voice"]
        if args.get("language"):
            fields["language"] = args["language"]
        return tool_result(client.add_clip(args["project_id"], **fields))
    if name == "update_line":
        fields = {key: args[key] for key in (
            "text", "start", "voice", "language", "attitude", "speed", "volume",
        ) if key in args}
        if "trim_start" in args:
            fields["trimStart"] = args["trim_start"]
        if "trim_end" in args:
            fields["trimEnd"] = args["trim_end"]
        return tool_result(client.update_clip(args["project_id"], args["clip_id"], **fields))
    if name == "delete_line":
        client.delete_clip(args["project_id"], args["clip_id"])
        return tool_result({"deleted": args["clip_id"]})
    if name == "generate_line":
        return tool_result(client.generate_clip(args["project_id"], args["clip_id"]))
    if name == "generate_all":
        return tool_result(client.generate_all(args["project_id"], args.get("missing_only", True)))
    if name == "set_background":
        project = client.project(args["project_id"])
        track_id = args.get("track_id")
        if not track_id:
            track = next((t for t in project.get("tracks", []) if t.get("kind") in ("ambience", "music")), None)
            if not track:
                return tool_result("El proyecto no tiene pista de ambiente o música", True)
            track_id = track["id"]
        clip = client.upload_audio(args["project_id"], track_id, args["audio_file"], args.get("start", 0), args.get("name"))
        if args.get("volume") is not None:
            clip = client.update_clip(args["project_id"], clip["id"], volume=args["volume"])
        return tool_result(clip)
    if name == "configure_ducking":
        fields = {}
        if "enabled" in args:
            fields["enabled"] = args["enabled"]
        if "amount_db" in args:
            fields["amountDb"] = args["amount_db"]
        if "attack_ms" in args:
            fields["attackMs"] = args["attack_ms"]
        if "release_ms" in args:
            fields["releaseMs"] = args["release_ms"]
        if "threshold_db" in args:
            fields["thresholdDb"] = args["threshold_db"]
        if fields:
            return tool_result(client.set_ducking(args["project_id"], **fields))
        return tool_result(client.ducking(args["project_id"]))
    if name == "start_zonos":
        return tool_result(client.start_zonos())
    if name == "get_compliance":
        return tool_result(client.compliance(args["project_id"]))
    if name == "configure_compliance":
        fields = {}
        for key in ("enabled", "disclosure", "author", "publisher", "rights", "contact"):
            if key in args:
                fields[key] = args[key]
        if "voice_type" in args:
            fields["voiceType"] = args["voice_type"]
        if fields:
            return tool_result(client.set_compliance(args["project_id"], **fields))
        return tool_result(client.compliance(args["project_id"]))
    if name == "list_pronunciation":
        return tool_result(client.pronunciation(args["project_id"]))
    if name == "add_pronunciation_entry":
        fields = {key: args[key] for key in (
            "find", "replace", "term", "alias", "word", "phonemes", "language",
        ) if key in args}
        if "match_case" in args:
            fields["matchCase"] = args["match_case"]
        if "whole_word" in args:
            fields["wholeWord"] = args["whole_word"]
        return tool_result(client.add_pronunciation_entry(args["project_id"], args["kind"], fields))
    if name == "update_pronunciation_entry":
        fields = {key: args[key] for key in (
            "find", "replace", "term", "alias", "word", "phonemes", "enabled", "language",
        ) if key in args}
        if "match_case" in args:
            fields["matchCase"] = args["match_case"]
        if "whole_word" in args:
            fields["wholeWord"] = args["whole_word"]
        return tool_result(client.update_pronunciation_entry(
            args["project_id"], args["kind"], args["entry_id"], fields,
        ))
    if name == "delete_pronunciation_entry":
        client.delete_pronunciation_entry(args["project_id"], args["kind"], args["entry_id"])
        return tool_result({"deleted": args["entry_id"]})
    if name == "preview_pronunciation":
        return tool_result(client.preview_pronunciation(
            args["project_id"], args.get("text"), args.get("language"),
        ))
    if name == "export_lexicon":
        content = client.export_lexicon(args["project_id"], args.get("format", "json"))
        if args.get("output_path"):
            Path(args["output_path"]).write_text(content, encoding="utf-8")
            return tool_result({"saved_to": args["output_path"], "characters": len(content)})
        return tool_result(content)
    if name == "import_lexicon":
        return tool_result(client.import_lexicon(
            args["project_id"], args["path"], bool(args.get("merge", False)),
        ))
    if name == "preview_rerender":
        return tool_result(client.rerender(
            args["project_id"], True, bool(args.get("include_pending", False)), args.get("clip_ids"),
        ))
    if name == "rerender_changed":
        return tool_result(client.rerender(
            args["project_id"], False, bool(args.get("include_pending", False)), args.get("clip_ids"),
        ))
    if name == "set_clip_lock":
        return tool_result(client.set_clip_lock(
            args["project_id"], args["clip_id"], bool(args.get("locked", True)),
        ))
    if name == "list_takes":
        return tool_result(client.takes(args["project_id"], args["clip_id"]))
    if name == "save_take":
        return tool_result(client.save_take(args["project_id"], args["clip_id"], args.get("label")))
    if name == "use_take":
        return tool_result(client.activate_take(args["project_id"], args["clip_id"], args["take_id"]))
    if name == "delete_take":
        client.delete_take(args["project_id"], args["clip_id"], args["take_id"])
        return tool_result({"deleted": args["take_id"]})
    if name == "qa_project":
        return tool_result(client.qa(
            args["project_id"], bool(args.get("retry", False)),
            int(args.get("max_retries", 1) or 1), args.get("wer_threshold"),
            args.get("transcripts"),
        ))
    if name == "render_project":
        result = client.render(args["project_id"], args.get("loudness", "none"), args.get("draft", False))
        if args.get("output_path"):
            target = client.download(result["url"], args["output_path"])
            result["saved_to"] = str(target)
        return tool_result(result)
    if name == "list_chapters":
        return tool_result(client.chapters(args["project_id"]))
    if name == "export_package":
        return tool_result(client.package(args["project_id"], args.get("loudness", "none")))
    if name == "preflight_project":
        return tool_result(client.preflight(args["project_id"], args.get("loudness", "none")))
    if name == "export_subtitles":
        text = client.subtitles(args["project_id"], args.get("format", "srt"))
        if args.get("output_path"):
            Path(args["output_path"]).write_text(text, encoding="utf-8")
            return tool_result({"saved_to": args["output_path"], "characters": len(text)})
        return tool_result(text)
    if name == "split_line":
        return tool_result(client.split_clip(args["project_id"], args["clip_id"], float(args["at"])))
    if name == "move_line":
        return tool_result(client.transfer_clip(
            args["project_id"], args["clip_id"], args["target_project_id"],
            args.get("mode", "move"), args.get("start"),
        ))
    if name == "get_history":
        return tool_result(client.history(args["project_id"]))
    if name == "undo_change":
        return tool_result(client.undo(args["project_id"]))
    if name == "redo_change":
        return tool_result(client.redo(args["project_id"]))
    return tool_result(f"Herramienta desconocida: {name}", True)


def handle(message: dict) -> dict | None:
    method = message.get("method")
    message_id = message.get("id")
    if message_id is None:
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": message_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "aibook-studio", "version": "0.2.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": message_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": message_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") or {}
        try:
            result = call_tool(params.get("name", ""), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": message_id, "result": result}
        except StudioError as exc:
            return {"jsonrpc": "2.0", "id": message_id, "result": tool_result(str(exc), True)}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": message_id, "result": tool_result(f"{type(exc).__name__}: {exc}", True)}
    return {
        "jsonrpc": "2.0", "id": message_id,
        "error": {"code": -32601, "message": f"Método no soportado: {method}"},
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(message)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
