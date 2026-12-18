# AIbook Studio

El estudio recuerda el último libro y la frase seleccionada en este navegador. La vista inicial es **Guion** y el editor de pistas sigue disponible en **Mezcla**. El motor de voz es ZONOS3-Mini (`http://127.0.0.1:9931`).

Incluye un proyecto demo con 34 clips reales ("Fiesta Tech en Tokio") cargado en el primer arranque.

## Crear y revisar

1. En **Biblioteca**, crea un proyecto o importa un EPUB, DOCX, guion JSON o texto normal. Separa los párrafos con saltos de línea. La importación de texto propone una voz española y divide los párrafos largos. Puedes cambiar el título desde Biblioteca.
2. En **Personajes**, prueba una misma frase con distintas voces. «Aplicar a sus líneas» actualiza las intervenciones desbloqueadas del personaje. «Narrador único» reasigna el guion desbloqueado. Los perfiles guardados se reutilizan en este navegador. Los WAV de referencia permanecen en el servidor de Studio. Usa grabaciones autorizadas.
3. En **Guion**, filtra por capítulo, estado o personaje. Selecciona una frase para editarla o marca varias casillas. Sin selección se generan las pendientes del filtro actual. La duración indicada es una estimación. La cola usa la media observada al avanzar.
4. **Pausar** deja terminar la frase en curso. Al cerrar la pestaña, la API continúa trabajando. Al reiniciar la API, la cola recuperada queda en pausa. Reanuda o descarta las pendientes antes de crear otra cola para el libro. Usa un solo proceso de API. Una interrupción abrupta puede requerir repetir la última línea.
5. **Sugerir** propone ritmo, volumen e intervalo. Para usar IA, define `AIBOOK_OLLAMA_MODEL` con un modelo instalado en Ollama en 127.0.0.1, puerto 11434. Al pedir una sugerencia se envía la frase y su contexto inmediato a esa instancia local. Si el modelo no está configurado o falla, se usan reglas locales. La pantalla identifica el origen. La interpretación vocal depende del motor.
6. Escucha, compara tomas y aprueba cada intervención. **Lector** permite volver a la frase activa. **Ajustar tiempos** reorganiza las frases según sus duraciones y pausas. Es opcional, se puede deshacer y mantiene fijas la música y el ambiente. Revisa los cruces de voz en Mezcla.
7. En **Exportar**, salta a cada incidencia, revisa la calidad y configura la sonoridad. Un borrador parcial puede contener silencios o versiones anteriores. La exportación final exige audio vigente en pistas audibles. Los formatos M4B y MP3 usan FFmpeg.
8. **Herramientas** conserva los accesos del editor anterior, incluido regenerar solo los cambios. En **Mezcla** puedes arrastrar clips a otros proyectos y editar pistas, volumen, fundidos, capítulos y metadatos.

Un conflicto de revisión detiene el guardado. Descarga la copia local antes de recargar y reconciliar cambios. El JSON contiene referencias a WAV. Para una copia completa conserva todo el directorio de datos. El historial y las tomas retienen audios para deshacer. El uso de disco puede crecer con las regeneraciones.

## Pruebas y automatización

Desde la raíz, con el entorno de Studio activado, ejecuta `python studio/test_studio.py`. Para probar síntesis real y exportar en una carpeta temporal usa `python studio/smoke_local.py --port 9931` con el motor en marcha. En qwen3-tts-frontend ejecuta `npm run lint` y `npm run build`.

~~~bash
python studio/cli.py issues PROYECTO
python studio/cli.py queue PROYECTO start CLIP1 CLIP2
python studio/cli.py queue PROYECTO status
python studio/cli.py queue PROYECTO pause
python studio/cli.py queue PROYECTO resume
python studio/cli.py queue PROYECTO retry
python studio/cli.py direction PROYECTO CLIP1
python studio/cli.py render PROYECTO --draft
~~~

En MCP se llaman `export_issues`, `generation_queue`, `suggest_direction` y `render_project` (draft opcional). La acción clear descarta la lista sin borrar los audios generados.

## Docker opcional

Desde la raíz ejecuta `docker compose -f docker/docker-compose.studio.yml up --build`. Abre http://127.0.0.1:5173/studio. Los proyectos usan el volumen studio-data. Configura ZONOS_URL con una dirección accesible desde el contenedor. Por defecto usa host.docker.internal en el puerto 9931. El inicio automático del motor desde Studio solo está disponible en Windows nativo. El despliegue clásico sigue en docker/docker-compose.yml. La API de Studio está diseñada para uso local, sin autenticación.

## Arranque

```bash
cd aibook

# 1) Dependencias del estudio (Python + numpy; no necesita torch)
python -m venv .venv-studio
.venv-studio/Scripts/python.exe -m pip install -r studio/requirements.txt

# 2) En otra terminal PowerShell, define AIBOOK_ZONOS_SCRIPT con la ruta del lanzador de tu motor
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:AIBOOK_ZONOS_SCRIPT"

# 3) API del estudio (:8787)
.venv-studio/Scripts/python.exe studio/cli.py serve

# 4) Frontend (:5173)
cd qwen3-tts-frontend
npm install
npm run dev
```

Abre `http://127.0.0.1:5173/studio`.

La API guarda proyectos en `studio/data/projects`, audios en `studio/data/audio` y mezclas en `studio/data/exports`.

## Interfaz

- **Transporte**: reproducir, pausa, detener y clic en la regla para mover el cursor.
- **Pistas**: Diálogo, Fondo/Ambiente, Música y Efectos. Volumen y silencio por pista.
- **Clips**: arrastrar para mover, tirar de los bordes para recortar, forma de onda real, estado (listo, pendiente, desactualizado, error).
- **Inspector**: texto, personaje, voz ZONOS3, idioma, actitud, velocidad, semilla, inicio, recortes, volumen, fundidos.
- **Guion**: lista de líneas con tiempos y estado.
- **Personajes**: reparto con voz, idioma, actitud, velocidad y color.
- **Banco de voces**: las 27 voces ZONOS con idioma, género y estilo.
- **Importar**: guion JSON estilo Wattpad (`titulo`, `personajes`, `lineas`, `fondo`) o libro EPUB/DOCX con capítulos, personajes y elenco propuesto.
- **Generar pendientes**: pide a ZONOS3 todas las líneas sin audio.
- **Renderizar WAV**: mezcla todas las pistas con recortes, volumen y fundidos.
- **Exportar SRT**: descarga los diálogos como subtítulos `SRT` (o `VTT` por API/CLI).
- **Dividir en cursor**: parte un clip en dos en la posición del cursor; cada mitad conserva su audio y sus recortes.
- **Capítulos manuales**: pulsa **Capítulo** en la barra de transporte para marcar la posición del cursor. Arrastra el marcador en la pista de capítulos para moverlo. En el inspector puedes cambiar el nombre, el inicio o eliminarlo. Se guardan en el proyecto y se usan al exportar el paquete.
- **Proyectos como pestañas**: cambia de proyecto con un clic. Arrastra un clip por su asa a otra pestaña para moverlo (mantén `Alt` para copiarlo).
- **Atajos**: `Espacio` reproduce o pausa, `Supr` elimina el clip seleccionado, `S` divide el clip en el cursor, `Ctrl+Z` deshace y `Ctrl+Shift+Z` rehace.
- **Historial**: botones deshacer/rehacer en la barra superior. Cada proyecto guarda hasta 60 revisiones.
- **Vista liquid glass**: paneles translúcidos con desenfoque, bordes redondeados y transiciones suaves. El clip muestra inicio y duración mientras se arrastra.

## Actitud e idioma

ZONOS3-Mini no tiene un campo de estilo. La actitud se guarda como etiqueta del clip y se aplica con velocidad y volumen sugeridos (por ejemplo, `pensamiento` = velocidad 0.9 y volumen 0.72; `susurro` = volumen 0.65). El idioma cambia la pronunciación (`es`, `en`, `ja`, `zh`, `fr`, `de`, `pt`, `ko`, `it`, `hi`, `te`).

## Sonoridad

El render acepta un preset de sonoridad en la barra superior o con `--loudness`:
`none`, `podcast-stereo` (-16 LUFS), `podcast-mono` (-19 LUFS) y `audiobook-acx` (-20 LUFS, pico -3 dB).
La medición usa la curva K de ITU-R BS.1770 con compuertas. La respuesta incluye `lufs`, `peakDb`, `rmsDb` y `gainDb`.

## Lanzador (API + Studio)

`AIbook Studio.exe` (raíz del repo) es la aplicación de escritorio; `scripts/build-launcher.ps1` la compila y `scripts/create-desktop-shortcut.ps1` crea el acceso directo **AIbook Studio** en el Escritorio.

En Windows, `scripts/AIbook-Studio.cmd` y `scripts/ZONOS3-AIbook.cmd` llaman a `scripts/launch-aibook.ps1`. El lanzador enciende ZONOS3-Mini si no está activo (`AIBOOK_ZONOS_SCRIPT` o el `start-zonos.ps1` habitual), inicia la API (`:8787`) y el frontend (`:5173`) en segundo plano si no están corriendo, espera a que respondan, abre `http://127.0.0.1:5173/studio` y guarda los logs en `studio/data/logs/`. Los PID se guardan en `studio/data/run/` para detenerlos con `-Stop`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch-aibook.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch-aibook.ps1 -NoZonos -NoBrowser
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch-aibook.ps1 -Stop
```

## Encender ZONOS3 desde el Studio

Si el indicador de la barra superior dice **ZONOS3 sin conexión**, aparece el botón **Encender ZONOS3**: inicia `start-zonos.ps1` en una ventana nueva y espera a que responda. La API es `POST /api/zonos/start` (devuelve `started`, `available`, `message`; 404 si falta el script, 400 fuera de Windows). También está en CLI `start-zonos` y en MCP `start_zonos`. La ruta del script se busca en `AIBOOK_ZONOS_SCRIPT`, `scripts/start-zonos.ps1` del repo o la ruta local habitual.

## Voces con referencia y lector sincronizado

- **Voz clonada por personaje:** sube un WAV de referencia con `POST /api/projects/{pid}/characters/{cid}/reference?text=...` (cuerpo WAV, mínimo 1 s). El personaje guarda `referenceAudio` y `referenceText`. Al generar, la API envía `speaker_ref_b64` a ZONOS3 en lugar de `voice`.
- **Lector:** el botón **Lector** de la barra superior abre el guion sincronizado con la mezcla renderizada. Muestra el personaje, su color, el tipo de línea y la emoción (`attitude`), resalta la línea activa y hace scroll automático. Permite saltar de línea, pausar, ver el progreso y volver a reproducir. Si no hay mezcla renderizada, reproduce las líneas en orden. La API es `GET /api/projects/{pid}/reader`; la última mezcla se guarda en `project.lastRender` al llamar a `POST /api/projects/{pid}/render`.

## Ducking de música

`studio/ducking.py` baja la música cuando hay voz. Se activa en el inspector del proyecto (**Ducking de música**) o con el comando `ducking`. El render separa la voz y la música, mide la voz con un umbral y aplica ataque y liberación a la ganancia de la música. El informe del render incluye `ducking` (`enabled`, `amountDb`, `activeRatio`, `minMusicGainDb`). El paquete y el preflight usan el mismo pipeline.

```bash
$PY studio/cli.py ducking demo-fiesta-tech --enable --amount-db -12 --attack-ms 80 --release-ms 350 --threshold-db -35
$PY studio/cli.py ducking demo-fiesta-tech --disable
```

## Capítulos y paquete

`studio/chapters.py` detecta capítulos (lista `chapters` del proyecto, campo `chapter` en clips, o pausas de 2 s) y exporta un paquete: `chapters.json`, M4B con capítulos, MP3 completo con capítulos ID3 CHAP/CTOC y un MP3 por capítulo. Si no hay ffmpeg, exporta WAV por capítulo y avisa. El paquete usa `imageio-ffmpeg` si está instalado (`pip install imageio-ffmpeg`).

```bash
$PY studio/cli.py chapters demo-fiesta-tech
$PY studio/cli.py package demo-fiesta-tech --loudness audiobook-acx
```

## Regenerar líneas cambiadas y bloquear clips

`studio/rerender.py` evita regenerar audio que no cambió:

- Cada clip guarda `audioSignature` (hash de texto, voz, idioma, actitud, velocidad y semilla) al generar o reemplazar su audio.
- Una línea está **cambiada** si su firma actual difiere de la guardada o si su estado es `stale`. Las líneas sin audio son **pendientes**.
- `plan_rerender` devuelve objetivos, omitidos y costo estimado (clips, caracteres, palabras, segundos de audio y de generación).
- Un clip con `locked: true` está protegido: no se regenera, no se edita, no se divide, no se elimina y no se le cambia la toma activa (la API responde 409).

```bash
$PY studio/cli.py rerender demo-fiesta-tech --preview
$PY studio/cli.py rerender demo-fiesta-tech --include-pending
$PY studio/cli.py lock-clip demo-fiesta-tech <clip_id>
$PY studio/cli.py lock-clip demo-fiesta-tech <clip_id> --off
```

API: `POST /api/projects/{id}/rerender` con `{"preview": true}` o `{"preview": false, "includePending": false, "clipIds": [...]}`. En la interfaz se usa con el botón de regenerar de la barra superior (vista previa y costo) y el botón **Bloquear** del inspector del clip. MCP: `preview_rerender`, `rerender_changed`, `set_clip_lock`.

## Diccionario de pronunciación

`studio/pronunciation.py` guarda un diccionario por proyecto en `project["pronunciation"]`:

- **Reglas** (`rules`): reemplazos de texto antes del TTS (`find` → `replace`, con `wholeWord`, `matchCase` y `language` opcional).
- **Alias** (`aliases`): nombres o siglas que se leen como otro texto (`term` → `alias`, palabra completa).
- **Fonemas** (`phonemes`): IPA por palabra (`word`, `phonemes`). Se guardan y se exportan en el lexicón; ZONOS3 no recibe IPA directamente, así que la reescritura usa reglas y alias.

Al generar un clip se aplican las reglas y luego los alias; el texto del guion no cambia. El clip guarda `spokenText` (lo que se envió al TTS). Si el diccionario cambia, `rerender` marca el clip como cambiado. El QA usa `spokenText` para la duración esperada y el WER.

```bash
$PY studio/cli.py pronunciation <proyecto>
$PY studio/cli.py add-pronunciation <proyecto> rules --find "AIbook" --replace "ey ai buk"
$PY studio/cli.py add-pronunciation <proyecto> aliases --term "Ximena" --alias "Jimena"
$PY studio/cli.py add-pronunciation <proyecto> phonemes --word "AIbook" --phonemes "ˈaɪ.bʊk"
$PY studio/cli.py delete-pronunciation <proyecto> rules <entry_id>
$PY studio/cli.py preview-pronunciation <proyecto> "AIbook suena"
$PY studio/cli.py preview-pronunciation <proyecto>
$PY studio/cli.py export-lexicon <proyecto> --format pls -o lexico.pls
$PY studio/cli.py import-lexicon <proyecto> lexico.pls --merge
```

API: `GET/PUT /api/projects/{id}/pronunciation`, `POST/PATCH/DELETE .../pronunciation/{rules|aliases|phonemes}[/{entry_id}]`, `POST .../pronunciation/preview`, `GET .../pronunciation/export?format=json|pls` y `POST .../pronunciation/import?merge=true` (acepta JSON o PLS). En la interfaz se abre con el botón de libro de la barra superior (**Diccionario de pronunciación**). MCP: `list_pronunciation`, `add_pronunciation_entry`, `update_pronunciation_entry`, `delete_pronunciation_entry`, `preview_pronunciation`, `export_lexicon`, `import_lexicon`.

## Voz sintética y cumplimiento

`studio/compliance.py` guarda la configuración de cumplimiento del proyecto en `project["compliance"]`:

- **Aviso de voz sintética** (`enabled`, `disclosure`): por defecto activo con texto en español.
- **Tipo de voz** (`voiceType`): `synthetic` (voz sintética) o `cloned` (voz clonada).
- **Metadatos** (`author`, `publisher`, `rights`, `contact`).

El paquete exportado incluye:
- `{proyecto}_compliance.json` con el documento de metadatos (`syntheticVoice`, modelo ZONOS3-Mini, aviso, autor, derechos, duración y capítulos).
- `{proyecto}_aviso-voz-sintetica.txt` con el aviso en texto (si está activo).
- Etiquetas en el M4B/MP3 (`title`, `album`, `artist`, `genre`, `comment`, `description`, `encoded_by`, `publisher`, `copyright`) con el aviso de voz sintética.
- El campo `compliance` en la respuesta de `package` y `GET/PUT /api/projects/{id}/compliance`.

```bash
$PY studio/cli.py compliance <proyecto>
$PY studio/cli.py set-compliance <proyecto> --enable --voice-type synthetic --author "Ana Pérez" --rights "© 2026"
$PY studio/cli.py set-compliance <proyecto> --disable
$PY studio/cli.py set-compliance <proyecto> --disclosure "Narrado con voces de IA."
```

API: `GET/PUT /api/projects/{id}/compliance`. En la interfaz se edita en la tarjeta **Voz sintética y cumplimiento** del inspector del proyecto; el modal del paquete muestra el aviso. MCP: `get_compliance`, `configure_compliance`.

## Historial de tomas y A/B

`studio/takes.py` guarda versiones de audio por línea:

- Al regenerar un clip, el servidor archiva la toma anterior y guarda la nueva como activa.
- Cada toma tiene su propio WAV (`{proyecto}_take_{id}.wav`) y los campos para restaurarla (recortes, volumen, fundidos, voz, idioma, actitud, velocidad, semilla).
- Fijar una toma (`activate`) copia esos campos y su audio al clip. Una toma activa no se puede eliminar.
- En el inspector del clip, la tarjeta **Tomas** permite escuchar, marcar **A** y **B** para comparar, **Usar** una toma o eliminarla.

```bash
$PY studio/cli.py takes <proyecto> <clip>
$PY studio/cli.py save-take <proyecto> <clip> --label "Toma final"
$PY studio/cli.py use-take <proyecto> <clip> <take_id>
$PY studio/cli.py delete-take <proyecto> <clip> <take_id>
```

API: `GET/POST /api/projects/{id}/clips/{clip}/takes`, `POST .../takes/{take}/activate`, `DELETE .../takes/{take}`. MCP: `list_takes`, `save_take`, `use_take`, `delete_take`.

## QA texto contra audio (WER)

`studio/qa.py` revisa cada clip de voz contra su texto:

- Marca `missing` si no hay audio, `error` si falló la generación.
- Mide la voz activa con ventanas RMS de 20 ms. Marca `skipped` si casi no hay voz y `truncated` si la voz es mucho más corta que el texto (más de 35 %).
- Con transcripciones (`transcripts` por ID de clip en la API, o campo `transcript` en el clip) calcula el WER con distancia de Levenshtein y marca `mismatch` si supera el umbral (0.15 por defecto).

`POST /api/projects/{id}/qa` con `{"retry": true, "maxRetries": 1}` regenera las tomas con problemas y guarda la mejor. Si la toma nueva es peor o falla, restaura la anterior. La respuesta incluye `report` y `retries`. En la interfaz se usa con el botón **QA** de la barra superior.

```bash
$PY studio/cli.py qa demo-fiesta-tech
$PY studio/cli.py qa demo-fiesta-tech --retry --max-retries 2 --wer-threshold 0.15
python studio/qa.py export.wav "texto de referencia"
```

## Preflight ACX

`studio/preflight.py` revisa una mezcla contra requisitos ACX: 44.1 kHz, 16 bits, RMS de -23 a -18 dB, pico ≤ -3 dB, ruido ≤ -60 dB y tono de sala de 1 a 5 s al inicio y al final. Se usa con `preflight <proyecto> --loudness audiobook-acx`, el botón **ACX** de la barra superior, o directamente sobre un WAV:

```bash
python studio/preflight.py export.wav
```

## Importar EPUB o DOCX

`studio/importers/` lee libros sin dependencias externas:

- `epub.py`: lee el spine y el índice (nav o NCX). Cada documento del spine es un capítulo; si hay un solo documento, divide por encabezados.
- `docx.py`: lee `word/document.xml`. Divide por estilos de título (`Heading1`, `Título 1`) o por títulos tipo `Capítulo N`.
- `cast.py`: separa narración y diálogo (comillas, rayas `—` y líneas `NOMBRE: texto`). Atribuye cada diálogo con verbos de habla (`dijo`, `preguntó`, `respondió`…) y detecta los personajes. Propone un elenco: un narrador y una voz ZONOS por personaje, con idioma y voces distintas cuando hay suficientes.

```bash
$PY studio/cli.py import-book novela.epub --preview
$PY studio/cli.py import-book novela.docx --language es
```

La API es `POST /api/projects/import-book?filename=libro.epub` (cuerpo binario; `preview=true` solo analiza). Crea el proyecto con los capítulos como marcadores manuales y las líneas listas para revisar y generar.

## CLI para agentes

```bash
PY=.venv-studio/Scripts/python.exe

$PY studio/cli.py health
$PY studio/cli.py voices --language es
$PY studio/cli.py demo
$PY studio/cli.py projects
$PY studio/cli.py show demo-fiesta-tech
$PY studio/cli.py add-line demo-fiesta-tech --character Mateo --text "Hola, bro" --attitude alegre
$PY studio/cli.py update-line demo-fiesta-tech <clip_id> --start 3.5 --volume 0.8
$PY studio/cli.py generate demo-fiesta-tech --clip <clip_id>
$PY studio/cli.py render demo-fiesta-tech -o mezcla.wav --loudness podcast-mono
$PY studio/cli.py subtitles demo-fiesta-tech -o subtitulos.srt
$PY studio/cli.py split-line demo-fiesta-tech <clip_id> --at 12.5
$PY studio/cli.py move-line demo-fiesta-tech <clip_id> --to otro-proyecto --mode move
$PY studio/cli.py chapters demo-fiesta-tech
$PY studio/cli.py package demo-fiesta-tech --loudness audiobook-acx
$PY studio/cli.py preflight demo-fiesta-tech --loudness audiobook-acx
$PY studio/cli.py ducking demo-fiesta-tech --enable --amount-db -12
$PY studio/cli.py import-book novela.epub --preview
$PY studio/cli.py history demo-fiesta-tech
$PY studio/cli.py undo demo-fiesta-tech
$PY studio/cli.py redo demo-fiesta-tech
$PY studio/cli.py set-background demo-fiesta-tech --file fondo.wav --start 0 --volume 0.2
$PY studio/cli.py qa demo-fiesta-tech --retry --max-retries 2
```

Añade `--json` a cualquier comando para salida JSON.

## MCP

`studio/mcp_server.py` habla MCP por stdio (JSON-RPC 2.0) y usa la API del estudio.

Configuración para un cliente MCP (`.mcp.json`):

```json
{
  "mcpServers": {
    "aibook-studio": {
      "command": "C:/ruta/a/aibook/.venv-studio/Scripts/python.exe",
      "args": ["C:/ruta/a/aibook/studio/mcp_server.py"],
      "env": { "AIBOOK_STUDIO_URL": "http://127.0.0.1:8787" }
    }
  }
}
```

Herramientas: `list_voices`, `list_projects`, `get_project`, `get_timeline`, `create_project`, `import_script`, `import_book`, `add_character`, `update_character`, `add_line`, `update_line`, `delete_line`, `split_line`, `move_line`, `get_history`, `undo_change`, `redo_change`, `generate_line`, `generate_all`, `set_background`, `configure_ducking`, `list_pronunciation`, `add_pronunciation_entry`, `update_pronunciation_entry`, `delete_pronunciation_entry`, `preview_pronunciation`, `export_lexicon`, `import_lexicon`, `get_compliance`, `configure_compliance`, `preview_rerender`, `rerender_changed`, `set_clip_lock`, `list_takes`, `save_take`, `use_take`, `delete_take`, `qa_project`, `render_project`, `preflight_project`, `list_chapters`, `export_package`, `export_subtitles`.

Imprime una configuración lista con:

```bash
.venv-studio/Scripts/python.exe studio/cli.py mcp-config
```

## Estructura

- `server.py`: API FastAPI (proyectos, clips, ZONOS, subida WAV, mezcla).
- `client.py`: cliente HTTP compartido.
- `cli.py`: interfaz de línea de comandos.
- `mcp_server.py`: servidor MCP por stdio.
- `build_demo.py`: regenera el proyecto demo desde los segmentos reales.
- `importers/`: importación de libros EPUB/DOCX con capítulos, personajes y propuesta de elenco.
- `qa.py`: QA texto contra audio (saltadas, truncadas, WER y reintentos con mejor toma).
- `takes.py`: historial de tomas por línea, activación y comparación A/B.
- `rerender.py`: regeneración de líneas cambiadas, bloqueo de clips y costo estimado.
- `pronunciation.py`: diccionario de pronunciación (reglas, alias, fonemas, importar/exportar lexicón).
- `compliance.py`: etiquetas de voz sintética, metadatos y aviso en la exportación.
- `assets/aibook-logo.ico`: icono de la aplicación y del acceso directo de escritorio.
- `scripts/launch-aibook.ps1`: lanzador de escritorio que enciende API y Studio.
- `scripts/AIbookLauncher.cs`: código de `AIbook Studio.exe`; `build-launcher.ps1` y `create-desktop-shortcut.ps1` lo compilan e instalan el acceso directo.
- `seed/`: proyecto demo y audio incluido.
