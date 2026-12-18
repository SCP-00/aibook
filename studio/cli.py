#!/usr/bin/env python3
"""AIbook Studio CLI.

Examples:
    python studio/cli.py serve
    python studio/cli.py demo
    python studio/cli.py lines demo-fiesta-tech
    python studio/cli.py add-line demo-fiesta-tech --character Mateo --text "Hola, bro" --attitude alegre
    python studio/cli.py generate demo-fiesta-tech --all
    python studio/cli.py render demo-fiesta-tech -o salida.wav
    python studio/cli.py mcp
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from client import StudioClient, StudioError, resolve_character

client = StudioClient()


def emit(value, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return
    if isinstance(value, list):
        if not value:
            print("(vacío)")
            return
        for item in value:
            print(item)
    elif isinstance(value, dict):
        print(json.dumps(value, ensure_ascii=False, indent=2))
    else:
        print(value)


def fmt_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds or 0))
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes):02d}:{rest:05.2f}"


def print_lines(project: dict) -> None:
    clips = sorted(project.get("clips", []), key=lambda c: c.get("start", 0))
    characters = {c["id"]: c for c in project.get("characters", [])}
    print(f"{project.get('title')}  ({project.get('id')})")
    print(f"{'#':>3}  {'inicio':>8}  {'fin':>8}  {'estado':<10}  {'personaje':<14}  texto")
    for index, clip in enumerate(clips, 1):
        character = characters.get(clip.get("characterId"), {})
        name = character.get("name") or clip.get("voice") or "—"
        text = str(clip.get("text") or "").replace("\n", " ")
        print(f"{index:>3}  {fmt_time(clip.get('start')):>8}  "
              f"{fmt_time(clip.get('start', 0) + clip.get('duration', 0)):>8}  "
              f"{str(clip.get('status')):<10}  {name[:14]:<14}  {text[:70]}")


def cmd_serve(args) -> None:
    import uvicorn
    from server import app
    uvicorn.run(app, host=args.host, port=args.port)


def cmd_mcp(args) -> None:
    import mcp_server
    mcp_server.main()


def cmd_health(args) -> None:
    emit(client.health(), args.json)


def cmd_voices(args) -> None:
    voices = client.voices()
    if args.language:
        voices = [v for v in voices if v.get("language") == args.language]
    if args.json:
        emit(voices, True)
        return
    for voice in voices:
        print(f"{voice['name']:<34} {voice['languageLabel']:<10} {voice['gender']:<10} {voice['styleLabel']}")


def cmd_projects(args) -> None:
    projects = client.projects()
    if args.json:
        emit(projects, True)
        return
    for project in projects:
        print(f"{project['id']:<34} {project['title'][:40]:<40} "
              f"{project['clipCount']:>3} clips  {fmt_time(project['duration'])}")


def cmd_new(args) -> None:
    emit(client.create_project(args.title, args.language, args.description or ""), args.json)


def cmd_demo(args) -> None:
    emit(client.demo(), args.json)


def cmd_show(args) -> None:
    project = client.project(args.project)
    if args.json:
        emit(project, True)
    else:
        print_lines(project)
        print("\nPersonajes:")
        for character in project.get("characters", []):
            print(f"  {character['id']:<18} {character['name']:<16} {character.get('voice')}  "
                  f"lang={character.get('language')} actitud={character.get('attitude')}")


def cmd_import(args) -> None:
    script = json.loads(Path(args.file).read_text(encoding="utf-8"))
    emit(client.import_script(script, args.title), args.json)


def cmd_import_book(args) -> None:
    result = client.import_book(args.file, args.title, args.language, args.preview)
    if args.json:
        emit(result, True)
        return
    if args.preview:
        print(f"Libro: {result['title']}  ({result['format'].upper()}, idioma {result['language']})")
        print(f"Capítulos: {len(result['chapters'])}  Líneas: {len(result['clips'])}  Palabras: {result['stats']['words']}")
        print("Capítulos:")
        for chapter in result["chapters"]:
            print(f"  {chapter['start']:>8.2f}s  {chapter['title']}")
        print("Elenco propuesto:")
        for character in result["characters"]:
            tag = " (narrador)" if character.get("narrator") else ""
            print(f"  {character['name']:<20} {character['voice']}  {character.get('lines', 0)} líneas{tag}")
        for warning in result.get("warnings") or []:
            print(f"  AVISO: {warning}")
        return
    print(f"Proyecto: {result['id']}  {result['title']}  ({len(result['clips'])} clips, {len(result['characters'])} personajes)")
    info = result.get("import") or {}
    print(f"Capítulos: {len(result.get('chapters') or [])}  Formato: {(info.get('format') or '').upper()}")
    for character in result.get("characters", []):
        print(f"  {character['name']:<20} {character.get('voice')}")
    for warning in info.get("warnings") or []:
        print(f"  AVISO: {warning}")


def cmd_characters(args) -> None:
    project = client.project(args.project)
    characters = project.get("characters", [])
    if args.json:
        emit(characters, True)
        return
    for character in characters:
        print(f"{character['id']:<18} {character['name']:<16} {character.get('voice')}  "
              f"lang={character.get('language')} actitud={character.get('attitude')} speed={character.get('speed')}")


def cmd_add_character(args) -> None:
    fields = {
        "name": args.name,
        "voice": args.voice,
        "language": args.language,
        "attitude": args.attitude,
        "speed": args.speed,
    }
    if args.color:
        fields["color"] = args.color
    if args.notes:
        fields["notes"] = args.notes
    emit(client.add_character(args.project, **fields), args.json)


def cmd_update_character(args) -> None:
    fields = {key: value for key, value in {
        "name": args.name, "voice": args.voice, "language": args.language,
        "attitude": args.attitude, "speed": args.speed, "color": args.color, "notes": args.notes,
    }.items() if value is not None}
    emit(client.update_character(args.project, args.character, **fields), args.json)


def cmd_delete_character(args) -> None:
    client.delete_character(args.project, args.character)
    print("Personaje eliminado")


def cmd_add_line(args) -> None:
    project = client.project(args.project)
    character = resolve_character(project, args.character)
    if args.character and not character:
        raise StudioError(f"No existe el personaje '{args.character}'")
    fields = {
        "text": args.text,
        "trackId": args.track,
        "characterId": character["id"] if character else None,
        "start": args.start,
        "attitude": args.attitude,
        "speed": args.speed,
        "volume": args.volume,
        "type": args.type,
    }
    if args.voice:
        fields["voice"] = args.voice
    if args.language:
        fields["language"] = args.language
    emit(client.add_clip(args.project, **fields), args.json)


def cmd_update_line(args) -> None:
    fields = {key: value for key, value in {
        "text": args.text, "start": args.start, "voice": args.voice, "language": args.language,
        "attitude": args.attitude, "speed": args.speed, "volume": args.volume,
        "trimStart": args.trim_start, "trimEnd": args.trim_end,
    }.items() if value is not None}
    emit(client.update_clip(args.project, args.clip, **fields), args.json)


def cmd_delete_line(args) -> None:
    client.delete_clip(args.project, args.clip)
    print("Clip eliminado")


def cmd_generate(args) -> None:
    if args.clip:
        results = [client.generate_clip(args.project, clip_id) for clip_id in args.clip]
        emit(results, args.json)
        return
    result = client.generate_all(args.project, missing_only=not args.all)
    if args.json:
        emit(result, True)
    else:
        print(f"Generados: {result['generated']}  Errores: {len(result['errors'])}")
        for error in result["errors"]:
            print(f"  {error['clipId']}: {error['error']}")


def cmd_render(args) -> None:
    result = client.render(args.project, args.loudness, args.draft)
    if args.output:
        target = client.download(result["url"], args.output)
        print(f"WAV -> {target}  ({result['duration']} s, {result.get('lufs')} LUFS, pico {result.get('peakDb')} dB)")
    else:
        emit(result, args.json)


def cmd_export(args) -> None:
    project = client.project(args.project)
    if args.output:
        Path(args.output).write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON -> {args.output}")
    else:
        emit(project, True)


def cmd_subtitles(args) -> None:
    text = client.subtitles(args.project, args.format)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"{args.format.upper()} -> {args.output}")
    else:
        print(text)


def cmd_split(args) -> None:
    result = client.split_clip(args.project, args.clip, args.at)
    if args.json:
        emit(result, True)
        return
    left, right = result["left"], result["right"]
    print(f"Dividido en {fmt_time(args.at)}")
    print(f"  izquierda {left['id']}  {fmt_time(left['start'])} → {fmt_time(left['start'] + left['duration'])}  {str(left.get('text') or '')[:50]}")
    print(f"  derecha   {right['id']}  {fmt_time(right['start'])} → {fmt_time(right['start'] + right['duration'])}  {str(right.get('text') or '')[:50]}")


def cmd_move(args) -> None:
    result = client.transfer_clip(args.project, args.clip, args.to, args.mode, args.start)
    if args.json:
        emit(result, True)
        return
    action = "Copiado" if result.get("mode") == "copy" else "Movido"
    print(f"{action} {args.clip} → {args.to} (nuevo id: {result['clip']['id']})")


def cmd_chapters(args) -> None:
    data = client.chapters(args.project)
    if args.json:
        emit(data, True)
        return
    for chapter in data.get("chapters", []):
        print(f"{chapter['index']:>2}. {fmt_time(chapter['start'])} → {fmt_time(chapter['end'])}  {chapter['title']}")


def cmd_package(args) -> None:
    result = client.package(args.project, args.loudness)
    if args.json:
        emit(result, True)
        return
    print(f"Paquete: {result.get('title')}  ({result.get('duration')} s, {len(result.get('chapters', []))} capítulos)")
    for item in result.get("files", []):
        print(f"  {item['kind']:<5} {item['name']}  ({item['size']} bytes)")
    for warning in result.get("warnings", []):
        print(f"  AVISO: {warning}")


def cmd_preflight(args) -> None:
    result = client.preflight(args.project, args.loudness)
    if args.json:
        emit(result, True)
        return
    print(f"Preflight ACX: {'PASA' if result.get('passed') else 'NO PASA'}")
    marks = {"pass": "OK", "warn": "AVISO", "fail": "FALLA"}
    for check in result.get("checks", []):
        mark = marks.get(check.get("status"), str(check.get("status")))
        print(f"  [{mark:<5}] {check.get('label')}: {check.get('value')} (objetivo: {check.get('target')})")


def cmd_rerender(args) -> None:
    result = client.rerender(
        args.project, preview=args.preview, include_pending=args.include_pending,
        clip_ids=args.clip or None,
    )
    if args.json:
        emit(result, True)
        return
    plan = result.get("plan") or {}
    summary = plan.get("summary") or {}
    print(f"Regenerar: {summary.get('toGenerate', 0)} clips · cambiadas {summary.get('changed', 0)} · "
          f"pendientes {summary.get('pending', 0)} · bloqueadas {summary.get('locked', 0)} · "
          f"sin cambios {summary.get('unchanged', 0)}")
    print(f"Costo estimado: {summary.get('characters', 0)} caracteres, {summary.get('words', 0)} palabras, "
          f"{summary.get('audioSeconds', 0)} s de audio, ~{summary.get('estimatedGenerationSeconds', 0)} s de generación")
    for target in plan.get("targets", []):
        print(f"  [REGENERAR] {target['clipId']}  {target['reason']}  {str(target.get('text') or '')[:60]}")
    if not args.preview:
        print(f"Generados: {result.get('generated', 0)}  Errores: {len(result.get('errors') or [])}")
        for error in result.get("errors") or []:
            print(f"  {error['clipId']}: {error['error']}")
    else:
        for item in plan.get("skipped", []):
            if item.get("locked"):
                print(f"  [BLOQUEADO] {item['clipId']}  {item['reason']}")


def cmd_lock_clip(args) -> None:
    clip = client.set_clip_lock(args.project, args.clip, not args.off)
    if args.json:
        emit(clip, True)
        return
    print(f"Clip {clip['id']}: {'bloqueado' if clip.get('locked') else 'desbloqueado'}")


def cmd_takes(args) -> None:
    data = client.takes(args.project, args.clip)
    if args.json:
        emit(data, True)
        return
    if not data.get("takes"):
        print("Sin tomas guardadas para este clip")
        return
    for take in data.get("takes", []):
        mark = "*" if take.get("id") == data.get("activeTakeId") else " "
        duration = take.get("duration") or take.get("sourceDuration") or 0
        print(f"{mark} {take['id']:<14} {take.get('label', ''):<16} {float(duration):6.2f}s  {take.get('voice', '')}  {take.get('createdAt', '')}")


def cmd_save_take(args) -> None:
    data = client.save_take(args.project, args.clip, args.label)
    if args.json:
        emit(data, True)
        return
    take = data.get("take") or {}
    print(f"Toma guardada: {take.get('id')} ({take.get('label')})  {take.get('audio')}")


def cmd_use_take(args) -> None:
    result = client.activate_take(args.project, args.clip, args.take)
    if args.json:
        emit(result, True)
        return
    clip = result.get("clip") or {}
    print(f"Toma activa: {result.get('activeTakeId')}  clip {clip.get('id')}  {float(clip.get('duration') or 0):.2f}s")


def cmd_delete_take(args) -> None:
    client.delete_take(args.project, args.clip, args.take)
    print("Toma eliminada")


def cmd_qa(args) -> None:
    result = client.qa(
        args.project, retry=args.retry, max_retries=args.max_retries,
        wer_threshold=args.wer_threshold,
    )
    if args.json:
        emit(result, True)
        return
    report = result.get("report", {})
    state = "PASA" if report.get("passed") else f"CON PROBLEMAS ({report.get('issueCount')})"
    print(f"QA texto/audio: {state} · {report.get('checked')} clips, {report.get('okCount')} bien")
    labels = {"skipped": "SALTADA", "truncated": "TRUNCADA", "missing": "SIN AUDIO", "error": "ERROR", "mismatch": "NO COINCIDE"}
    for issue in report.get("issues", []):
        mark = labels.get(issue.get("status"), str(issue.get("status")).upper())
        wer = f" · WER {issue['wer']:.2f}" if issue.get("wer") is not None else ""
        print(f"  [{mark:<10}] {issue.get('clipId')}  {issue.get('reason')}{wer}")
        print(f"               {str(issue.get('text') or '')[:70]}")
    for retry in result.get("retries", []):
        after = retry.get("after") or {}
        state_text = "mejorada" if retry.get("improved") else "se conserva la anterior"
        print(f"  Reintento {retry.get('clipId')}: {retry.get('attempts')} intento(s), {state_text} "
              f"({retry.get('before', {}).get('status')} → {after.get('status', '—')})")


def cmd_ducking(args) -> None:
    fields = {}
    if args.enable:
        fields["enabled"] = True
    if args.disable:
        fields["enabled"] = False
    if args.amount_db is not None:
        fields["amountDb"] = args.amount_db
    if args.attack_ms is not None:
        fields["attackMs"] = args.attack_ms
    if args.release_ms is not None:
        fields["releaseMs"] = args.release_ms
    if args.threshold_db is not None:
        fields["thresholdDb"] = args.threshold_db
    result = client.set_ducking(args.project, **fields) if fields else client.ducking(args.project)
    if args.json:
        emit(result, True)
        return
    data = result.get("ducking", {})
    state = "activado" if data.get("enabled") else "desactivado"
    print(f"Ducking de música: {state}")
    print(
        f"  Bajar: {abs(float(data.get('amountDb', 0))):.1f} dB · "
        f"ataque {float(data.get('attackMs', 0)):.0f} ms · "
        f"liberación {float(data.get('releaseMs', 0)):.0f} ms · "
        f"umbral {float(data.get('thresholdDb', 0)):.0f} dB"
    )


def cmd_start_zonos(args) -> None:
    result = client.start_zonos()
    if args.json:
        emit(result, True)
        return
    print(result.get("message") or "ZONOS3-Mini iniciado")


def cmd_compliance(args) -> None:
    data = client.compliance(args.project)
    if args.json:
        emit(data, True)
        return
    settings = data.get("compliance") or {}
    check = data.get("check") or {}
    state = "activado" if settings.get("enabled") else "desactivado"
    voice = "Voz sintética" if settings.get("voiceType") != "cloned" else "Voz clonada"
    print(f"Voz sintética y cumplimiento: aviso {state} · {voice}")
    print(f"  Aviso: {settings.get('disclosure')}")
    print(f"  Autor: {settings.get('author') or '—'} · Editorial: {settings.get('publisher') or '—'}")
    print(f"  Derechos: {settings.get('rights') or '—'} · Contacto: {settings.get('contact') or '—'}")
    marks = {"pass": "OK", "warn": "AVISO", "fail": "FALLA"}
    for item in check.get("checks", []):
        mark = marks.get(item.get("status"), str(item.get("status")).upper())
        print(f"  [{mark:<5}] {item.get('label')}: {item.get('value')}")
    metadata = data.get("metadata") or {}
    if metadata:
        print(f"  Metadatos: {metadata.get('title')} · {metadata.get('duration')} s · "
              f"{metadata.get('chapterCount')} capítulos · modelo {metadata.get('syntheticVoice', {}).get('model')}")


def cmd_set_compliance(args) -> None:
    fields = {}
    if args.enable:
        fields["enabled"] = True
    if args.disable:
        fields["enabled"] = False
    if args.voice_type:
        fields["voiceType"] = args.voice_type
    if args.disclosure is not None:
        fields["disclosure"] = args.disclosure
    if args.author is not None:
        fields["author"] = args.author
    if args.publisher is not None:
        fields["publisher"] = args.publisher
    if args.rights is not None:
        fields["rights"] = args.rights
    if args.contact is not None:
        fields["contact"] = args.contact
    result = client.set_compliance(args.project, **fields) if fields else client.compliance(args.project)
    if args.json:
        emit(result, True)
        return
    settings = result.get("compliance") or {}
    print(f"Aviso de voz sintética: {'activado' if settings.get('enabled') else 'desactivado'}")
    print(f"  Tipo: {'Voz sintética' if settings.get('voiceType') != 'cloned' else 'Voz clonada'}")
    print(f"  Aviso: {settings.get('disclosure')}")
    print(f"  Autor: {settings.get('author') or '—'} · Derechos: {settings.get('rights') or '—'}")


def cmd_pronunciation(args) -> None:
    data = client.pronunciation(args.project)
    if args.json:
        emit(data, True)
        return
    info = data.get("summary") or {}
    print(f"Diccionario de pronunciación: {info.get('rules', 0)} reglas · "
          f"{info.get('aliases', 0)} alias · {info.get('phonemes', 0)} fonemas")
    dictionary = data.get("pronunciation") or {}
    labels = {"rules": "Reglas", "aliases": "Alias", "phonemes": "Fonemas"}
    for kind in ("rules", "aliases", "phonemes"):
        items = dictionary.get(kind) or []
        if not items:
            continue
        print(f"{labels[kind]}:")
        for item in items:
            state = "" if item.get("enabled", True) else "  (desactivada)"
            if kind == "rules":
                flags = ["toda palabra" if item.get("wholeWord") else "subcadena",
                         "mayúsculas" if item.get("matchCase") else "sin distinguir mayúsculas"]
                print(f"  {item['id']:<14} {item['find']} → {item['replace']}  [{', '.join(flags)}]{state}")
            elif kind == "aliases":
                print(f"  {item['id']:<14} {item['term']} = {item['alias']}{state}")
            else:
                print(f"  {item['id']:<14} {item['word']} /{item['phonemes']}/{state}")


def cmd_add_pronunciation(args) -> None:
    kind = args.kind
    if kind == "rules":
        fields = {"find": args.find, "replace": args.replace,
                  "matchCase": args.match_case, "wholeWord": not args.substring}
    elif kind == "aliases":
        fields = {"term": args.term, "alias": args.alias}
    else:
        fields = {"word": args.word, "phonemes": args.phonemes}
    if args.language:
        fields["language"] = args.language
    result = client.add_pronunciation_entry(args.project, kind, fields)
    if args.json:
        emit(result, True)
        return
    entry = result.get("entry") or {}
    print(f"Entrada {entry.get('id')} añadida ({kind})")


def cmd_delete_pronunciation(args) -> None:
    client.delete_pronunciation_entry(args.project, args.kind, args.entry)
    print("Entrada de pronunciación eliminada")


def cmd_preview_pronunciation(args) -> None:
    result = client.preview_pronunciation(args.project, args.text) if args.text is not None else client.preview_pronunciation(args.project)
    if args.json:
        emit(result, True)
        return
    if args.text is not None:
        print(f"Original: {result.get('original')}")
        print(f"Habla:    {result.get('spoken')}")
        for match in result.get("matches") or []:
            print(f"  {match['term']} → {match['replacement']} ({match['count']}x)")
        if not result.get("changed"):
            print("Sin cambios")
        return
    print(f"Clips que cambian: {result.get('changed', 0)}")
    for item in result.get("changes") or []:
        print(f"  {item['clipId']}: {item['original'][:60]} → {item['spoken'][:60]}")


def cmd_export_lexicon(args) -> None:
    content = client.export_lexicon(args.project, args.format)
    if args.output:
        Path(args.output).write_text(content, encoding="utf-8")
        print(f"Lexicón {args.format.upper()} -> {args.output}")
    else:
        print(content)


def cmd_import_lexicon(args) -> None:
    result = client.import_lexicon(args.project, args.file, args.merge)
    if args.json:
        emit(result, True)
        return
    info = result.get("summary") or {}
    print(f"Lexicón importado: {info.get('rules', 0)} reglas · "
          f"{info.get('aliases', 0)} alias · {info.get('phonemes', 0)} fonemas")


def cmd_history(args) -> None:
    emit(client.history(args.project), args.json)


def cmd_undo(args) -> None:
    project = client.undo(args.project)
    if args.json:
        emit(project, True)
    else:
        print_lines(project)


def cmd_redo(args) -> None:
    project = client.redo(args.project)
    if args.json:
        emit(project, True)
    else:
        print_lines(project)


def cmd_upload(args) -> None:
    emit(client.upload_audio(args.project, args.track, args.file, args.start, args.name), args.json)


def cmd_background(args) -> None:
    project = client.project(args.project)
    track = next((t for t in project.get("tracks", []) if t.get("kind") in ("ambience", "music")), None)
    if not track:
        raise StudioError("El proyecto no tiene pista de ambiente o música")
    clip = client.upload_audio(args.project, track["id"], args.file, args.start, args.name)
    if args.volume is not None:
        clip = client.update_clip(args.project, clip["id"], volume=args.volume)
    emit(clip, args.json)


def cmd_mcp_config(args) -> None:
    root = Path(__file__).resolve().parent
    config = {
        "mcpServers": {
            "aibook-studio": {
                "command": sys.executable,
                "args": [str(root / "mcp_server.py")],
                "env": {"AIBOOK_STUDIO_URL": client.base_url},
            }
        }
    }
    print(json.dumps(config, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="Salida JSON para agentes")

    parser = argparse.ArgumentParser(description="AIbook Studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Arranca la API del estudio")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8787)
    serve.set_defaults(func=cmd_serve)

    mcp = sub.add_parser("mcp", help="Arranca el servidor MCP por stdio")
    mcp.set_defaults(func=cmd_mcp)

    health = sub.add_parser("health", parents=[common], help="Estado de la API y ZONOS")
    health.set_defaults(func=cmd_health)

    voices = sub.add_parser("voices", parents=[common], help="Lista las voces ZONOS")
    voices.add_argument("--language")
    voices.set_defaults(func=cmd_voices)

    projects = sub.add_parser("projects", parents=[common], help="Lista proyectos")
    projects.set_defaults(func=cmd_projects)

    new = sub.add_parser("new", parents=[common], help="Crea un proyecto")
    new.add_argument("title")
    new.add_argument("--language", default="es")
    new.add_argument("--description")
    new.set_defaults(func=cmd_new)

    demo = sub.add_parser("demo", parents=[common], help="Carga el proyecto demo")
    demo.set_defaults(func=cmd_demo)

    show = sub.add_parser("show", parents=[common], help="Muestra el proyecto y sus líneas")
    show.add_argument("project")
    show.set_defaults(func=cmd_show)

    imp = sub.add_parser("import", parents=[common], help="Importa un guion JSON estilo Wattpad")
    imp.add_argument("file")
    imp.add_argument("--title")
    imp.set_defaults(func=cmd_import)

    imp_book = sub.add_parser("import-book", parents=[common], help="Importa un EPUB o DOCX con capítulos y reparto")
    imp_book.add_argument("file")
    imp_book.add_argument("--title")
    imp_book.add_argument("--language")
    imp_book.add_argument("--preview", action="store_true", help="Solo analiza: muestra capítulos y elenco propuesto")
    imp_book.set_defaults(func=cmd_import_book)

    characters = sub.add_parser("characters", parents=[common], help="Lista personajes")
    characters.add_argument("project")
    characters.set_defaults(func=cmd_characters)

    add_char = sub.add_parser("add-character", parents=[common], help="Añade un personaje")
    add_char.add_argument("project")
    add_char.add_argument("--name", required=True)
    add_char.add_argument("--voice", required=True)
    add_char.add_argument("--language", default="es")
    add_char.add_argument("--attitude", default="neutral")
    add_char.add_argument("--speed", type=float, default=1.0)
    add_char.add_argument("--color")
    add_char.add_argument("--notes")
    add_char.set_defaults(func=cmd_add_character)

    upd_char = sub.add_parser("update-character", parents=[common], help="Edita un personaje")
    upd_char.add_argument("project")
    upd_char.add_argument("character")
    upd_char.add_argument("--name")
    upd_char.add_argument("--voice")
    upd_char.add_argument("--language")
    upd_char.add_argument("--attitude")
    upd_char.add_argument("--speed", type=float)
    upd_char.add_argument("--color")
    upd_char.add_argument("--notes")
    upd_char.set_defaults(func=cmd_update_character)

    del_char = sub.add_parser("delete-character", parents=[common], help="Elimina un personaje")
    del_char.add_argument("project")
    del_char.add_argument("character")
    del_char.set_defaults(func=cmd_delete_character)

    add_line = sub.add_parser("add-line", parents=[common], help="Añade una línea de diálogo")
    add_line.add_argument("project")
    add_line.add_argument("--character")
    add_line.add_argument("--text", required=True)
    add_line.add_argument("--start", type=float)
    add_line.add_argument("--voice")
    add_line.add_argument("--language")
    add_line.add_argument("--attitude", default="neutral")
    add_line.add_argument("--speed", type=float, default=1.0)
    add_line.add_argument("--volume", type=float, default=1.0)
    add_line.add_argument("--track", default="track_voice")
    add_line.add_argument("--type", default="dialogue")
    add_line.set_defaults(func=cmd_add_line)

    upd_line = sub.add_parser("update-line", parents=[common], help="Edita un clip")
    upd_line.add_argument("project")
    upd_line.add_argument("clip")
    upd_line.add_argument("--text")
    upd_line.add_argument("--start", type=float)
    upd_line.add_argument("--voice")
    upd_line.add_argument("--language")
    upd_line.add_argument("--attitude")
    upd_line.add_argument("--speed", type=float)
    upd_line.add_argument("--volume", type=float)
    upd_line.add_argument("--trim-start", type=float)
    upd_line.add_argument("--trim-end", type=float)
    upd_line.set_defaults(func=cmd_update_line)

    del_line = sub.add_parser("delete-line", parents=[common], help="Elimina un clip")
    del_line.add_argument("project")
    del_line.add_argument("clip")
    del_line.set_defaults(func=cmd_delete_line)

    generate = sub.add_parser("generate", parents=[common], help="Genera audio con ZONOS")
    generate.add_argument("project")
    generate.add_argument("--clip", action="append", help="ID de clip (repetible)")
    generate.add_argument("--all", action="store_true", help="Regenera también los clips listos")
    generate.set_defaults(func=cmd_generate)

    render = sub.add_parser("render", parents=[common], help="Mezcla el proyecto a WAV")
    render.add_argument("project")
    render.add_argument("--draft", action="store_true", help="Crear un borrador WAV parcial")
    issues = sub.add_parser("issues", parents=[common], help="Comprobar audio antes de exportar")
    issues.add_argument("project")
    issues.set_defaults(func=lambda args: emit(client.issues(args.project), args.json))
    direction = sub.add_parser("direction", parents=[common], help="Sugerir interpretación")
    direction.add_argument("project")
    direction.add_argument("clip")
    direction.set_defaults(func=lambda args: emit(client.direction(args.project, args.clip), args.json))
    queue = sub.add_parser("queue", parents=[common], help="Cola persistente de síntesis")
    queue.add_argument("project")
    queue.add_argument("action", choices=["status", "start", "pause", "resume", "retry", "clear"])
    queue.add_argument("ids", nargs="*")
    queue.set_defaults(func=lambda args: emit(client.queue(args.project, args.action, args.ids), args.json))
    render.add_argument("-o", "--output")
    render.add_argument("--loudness", default="none",
                         choices=["none", "podcast-stereo", "podcast-mono", "audiobook-acx"],
                         help="Preset de sonoridad de la mezcla")
    render.set_defaults(func=cmd_render)

    export = sub.add_parser("export", parents=[common], help="Exporta el proyecto a JSON")
    export.add_argument("project")
    export.add_argument("-o", "--output")
    export.set_defaults(func=cmd_export)

    subtitles = sub.add_parser("subtitles", parents=[common], help="Exporta subtítulos de los diálogos")
    subtitles.add_argument("project")
    subtitles.add_argument("--format", default="srt", choices=["srt", "vtt"])
    subtitles.add_argument("-o", "--output")
    subtitles.set_defaults(func=cmd_subtitles)

    split = sub.add_parser("split-line", parents=[common], help="Divide un clip en el segundo indicado")
    split.add_argument("project")
    split.add_argument("clip")
    split.add_argument("--at", type=float, required=True, help="Segundo absoluto de la línea de tiempo")
    split.set_defaults(func=cmd_split)

    move = sub.add_parser("move-line", parents=[common], help="Mueve o copia un clip a otro proyecto")
    move.add_argument("project")
    move.add_argument("clip")
    move.add_argument("--to", required=True, help="ID del proyecto destino")
    move.add_argument("--mode", choices=["move", "copy"], default="move")
    move.add_argument("--start", type=float)
    move.set_defaults(func=cmd_move)

    chapters = sub.add_parser("chapters", parents=[common], help="Lista los capítulos detectados")
    chapters.add_argument("project")
    chapters.set_defaults(func=cmd_chapters)

    package = sub.add_parser("package", parents=[common], help="Exporta el paquete de audiolibro con capítulos")
    package.add_argument("project")
    package.add_argument("--loudness", default="none",
                         choices=["none", "podcast-stereo", "podcast-mono", "audiobook-acx"],
                         help="Preset de sonoridad para la mezcla")
    package.set_defaults(func=cmd_package)

    preflight = sub.add_parser("preflight", parents=[common], help="Chequeo previo de exportación ACX")
    preflight.add_argument("project")
    preflight.add_argument("--loudness", default="none",
                           choices=["none", "podcast-stereo", "podcast-mono", "audiobook-acx"],
                           help="Preset de sonoridad para medir la mezcla")
    preflight.set_defaults(func=cmd_preflight)

    rerender = sub.add_parser("rerender", parents=[common], help="Regenera solo las líneas cambiadas")
    rerender.add_argument("project")
    rerender.add_argument("--preview", action="store_true", help="Solo muestra el plan y el costo estimado")
    rerender.add_argument("--include-pending", action="store_true", help="Incluye clips sin audio")
    rerender.add_argument("--clip", action="append", help="ID de clip concreto (repetible)")
    rerender.set_defaults(func=cmd_rerender)

    lock_clip = sub.add_parser("lock-clip", parents=[common], help="Bloquea o desbloquea un clip")
    lock_clip.add_argument("project")
    lock_clip.add_argument("clip")
    lock_clip.add_argument("--off", action="store_true", help="Desbloquea el clip")
    lock_clip.set_defaults(func=cmd_lock_clip)

    takes = sub.add_parser("takes", parents=[common], help="Lista las tomas guardadas de un clip")
    takes.add_argument("project")
    takes.add_argument("clip")
    takes.set_defaults(func=cmd_takes)

    save_take = sub.add_parser("save-take", parents=[common], help="Guarda el audio actual del clip como toma")
    save_take.add_argument("project")
    save_take.add_argument("clip")
    save_take.add_argument("--label")
    save_take.set_defaults(func=cmd_save_take)

    use_take = sub.add_parser("use-take", parents=[common], help="Fija una toma como audio activo del clip")
    use_take.add_argument("project")
    use_take.add_argument("clip")
    use_take.add_argument("take")
    use_take.set_defaults(func=cmd_use_take)

    del_take = sub.add_parser("delete-take", parents=[common], help="Elimina una toma no activa")
    del_take.add_argument("project")
    del_take.add_argument("clip")
    del_take.add_argument("take")
    del_take.set_defaults(func=cmd_delete_take)

    qa = sub.add_parser("qa", parents=[common], help="Revisa el audio contra el texto (saltadas, truncadas, WER)")
    qa.add_argument("project")
    qa.add_argument("--retry", action="store_true", help="Regenera las tomas malas y conserva la mejor")
    qa.add_argument("--max-retries", type=int, default=1, help="Intentos por clip (1 a 3)")
    qa.add_argument("--wer-threshold", type=float, help="WER máximo permitido (0.15 por defecto)")
    qa.set_defaults(func=cmd_qa)

    start_zonos = sub.add_parser("start-zonos", parents=[common], help="Enciende ZONOS3-Mini si no está activo")
    start_zonos.set_defaults(func=cmd_start_zonos)

    compliance = sub.add_parser("compliance", parents=[common], help="Muestra el aviso de voz sintética y los metadatos")
    compliance.add_argument("project")
    compliance.set_defaults(func=cmd_compliance)

    set_comp = sub.add_parser("set-compliance", parents=[common], help="Configura el aviso de voz sintética y los metadatos")
    set_comp.add_argument("project")
    comp_toggle = set_comp.add_mutually_exclusive_group()
    comp_toggle.add_argument("--enable", action="store_true", help="Activa el aviso de voz sintética")
    comp_toggle.add_argument("--disable", action="store_true", help="Desactiva el aviso")
    set_comp.add_argument("--voice-type", choices=["synthetic", "cloned"], help="Tipo de voz")
    set_comp.add_argument("--disclosure", help="Texto del aviso")
    set_comp.add_argument("--author")
    set_comp.add_argument("--publisher")
    set_comp.add_argument("--rights")
    set_comp.add_argument("--contact")
    set_comp.set_defaults(func=cmd_set_compliance)

    pronunciation = sub.add_parser("pronunciation", parents=[common], help="Muestra el diccionario de pronunciación")
    pronunciation.add_argument("project")
    pronunciation.set_defaults(func=cmd_pronunciation)

    add_pron = sub.add_parser("add-pronunciation", parents=[common], help="Añade una regla, alias o fonema")
    add_pron.add_argument("project")
    add_pron.add_argument("kind", choices=["rules", "aliases", "phonemes"])
    add_pron.add_argument("--find")
    add_pron.add_argument("--replace")
    add_pron.add_argument("--term")
    add_pron.add_argument("--alias")
    add_pron.add_argument("--word")
    add_pron.add_argument("--phonemes")
    add_pron.add_argument("--match-case", action="store_true", help="Distinguir mayúsculas (reglas)")
    add_pron.add_argument("--substring", action="store_true", help="Reemplazar dentro de palabras (reglas)")
    add_pron.add_argument("--language", help="Código de idioma (ej. es); por defecto, todos")
    add_pron.set_defaults(func=cmd_add_pronunciation)

    del_pron = sub.add_parser("delete-pronunciation", parents=[common], help="Elimina una entrada del diccionario")
    del_pron.add_argument("project")
    del_pron.add_argument("kind", choices=["rules", "aliases", "phonemes"])
    del_pron.add_argument("entry")
    del_pron.set_defaults(func=cmd_delete_pronunciation)

    preview_pron = sub.add_parser("preview-pronunciation", parents=[common], help="Muestra el texto reescrito para TTS")
    preview_pron.add_argument("project")
    preview_pron.add_argument("text", nargs="?")
    preview_pron.set_defaults(func=cmd_preview_pronunciation)

    export_lex = sub.add_parser("export-lexicon", parents=[common], help="Exporta el lexicón a JSON o PLS (XML)")
    export_lex.add_argument("project")
    export_lex.add_argument("--format", default="json", choices=["json", "pls"])
    export_lex.add_argument("-o", "--output")
    export_lex.set_defaults(func=cmd_export_lexicon)

    import_lex = sub.add_parser("import-lexicon", parents=[common], help="Importa un lexicón JSON o PLS")
    import_lex.add_argument("project")
    import_lex.add_argument("file")
    import_lex.add_argument("--merge", action="store_true", help="Combina con el diccionario actual")
    import_lex.set_defaults(func=cmd_import_lexicon)

    ducking = sub.add_parser("ducking", parents=[common], help="Configura el ducking de música bajo la voz")
    ducking.add_argument("project")
    toggle = ducking.add_mutually_exclusive_group()
    toggle.add_argument("--enable", action="store_true", help="Activa el ducking")
    toggle.add_argument("--disable", action="store_true", help="Desactiva el ducking")
    ducking.add_argument("--amount-db", type=float, help="Cuánto baja la música (dB, de -36 a 0)")
    ducking.add_argument("--attack-ms", type=float, help="Tiempo de ataque en ms")
    ducking.add_argument("--release-ms", type=float, help="Tiempo de liberación en ms")
    ducking.add_argument("--threshold-db", type=float, help="Umbral de voz en dB")
    ducking.set_defaults(func=cmd_ducking)

    history = sub.add_parser("history", parents=[common], help="Estado del historial de cambios")
    history.add_argument("project")
    history.set_defaults(func=cmd_history)

    undo = sub.add_parser("undo", parents=[common], help="Deshace el último cambio")
    undo.add_argument("project")
    undo.set_defaults(func=cmd_undo)

    redo = sub.add_parser("redo", parents=[common], help="Rehace el último cambio deshecho")
    redo.add_argument("project")
    redo.set_defaults(func=cmd_redo)

    upload = sub.add_parser("upload", parents=[common], help="Sube un WAV a una pista")
    upload.add_argument("project")
    upload.add_argument("--track", required=True)
    upload.add_argument("--file", required=True)
    upload.add_argument("--start", type=float, default=0.0)
    upload.add_argument("--name")
    upload.set_defaults(func=cmd_upload)

    background = sub.add_parser("set-background", parents=[common], help="Añade música o ambiente")
    background.add_argument("project")
    background.add_argument("--file", required=True)
    background.add_argument("--start", type=float, default=0.0)
    background.add_argument("--volume", type=float)
    background.add_argument("--name")
    background.set_defaults(func=cmd_background)

    mcp_config = sub.add_parser("mcp-config", help="Imprime la configuración MCP")
    mcp_config.set_defaults(func=cmd_mcp_config)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except StudioError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
