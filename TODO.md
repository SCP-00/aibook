# AIbook Studio — TODO

Orden de trabajo: primero los módulos base más difíciles y transversales.
Así los cambios posteriores son más fáciles y no hay que rehacer la base.

Metodología modular: cada función vive en su propio archivo en `studio/` y se
conecta a la API, CLI, MCP e interfaz por interfaces pequeñas.

## Fase 1 — Base (lo más difícil y estructural primero)

- [x] **Historial y deshacer/rehacer** — módulo `studio/history.py`.
      Revisiones por proyecto. API `/history`, `/undo`, `/redo`. Botones en la
      interfaz y atajos `Ctrl+Z`, `Ctrl+Shift+Z`, `Ctrl+Y`. CLI y MCP.
- [x] **Pipeline de render modular + presets de sonoridad** — módulos
      `studio/audio_io.py`, `studio/render.py` y `studio/loudness.py`.
      Medición LUFS con curva K BS.1770. Presets: podcast estéreo (-16 LUFS),
      podcast mono (-19 LUFS), audiolibro ACX (-20 LUFS, pico -3 dB).
      Informe con LUFS, pico RMS y ganancia. Selector en la interfaz.
- [x] **Preflight ACX y validaciones de exportación** — `studio/preflight.py`.
      RMS, pico, piso de ruido, frecuencia, bits, canales, duración y tono de
      sala (1 a 5 s). Informe con estados pass/fail. API, CLI, MCP y botón ACX.
      Módulo ejecutable sobre un WAV: `python studio/preflight.py archivo.wav`.
- [x] **Capítulos y exportación de paquete** — `studio/chapters.py`.
      Detección por lista `chapters`, campo `chapter` o pausas de 2 s.
      Paquete con `chapters.json`, M4B, MP3 completo con ID3 CHAP/CTOC y MP3
      por capítulo. Usa ffmpeg (`imageio-ffmpeg` si falta). API, CLI, MCP y UI.
      Marcadores manuales en la línea de tiempo (crear, mover, renombrar y eliminar).
- [x] **Ducking de música bajo la voz** — `studio/ducking.py`.
      Baja la música cuando hay diálogo. Usa el pipeline de render
      (`render.py` separa voz y música y aplica ganancia con ataque y liberación).
      Configuración por proyecto (`enabled`, `amountDb`, `attackMs`, `releaseMs`,
      `thresholdDb`). API `/ducking`, CLI `ducking`, MCP `configure_ducking` y
      controles en el inspector del proyecto.
- [x] **QA texto contra audio (WER)** — `studio/qa.py`.
      Detecta líneas truncadas o saltadas. Reintentos automáticos y mejores
      tomas.
- [x] **Importar EPUB/DOCX con capítulos y reparto** — `studio/importers/`.
      Detecta capítulos y personajes. Propone elenco.

## Fase 2 — Flujos de trabajo

- [x] **Historial de tomas con comparación A/B** — `studio/takes.py`.
      Guardar tomas por línea, escuchar y fijar una.
- [x] **Regenerar solo líneas cambiadas y bloquear clips** — `studio/rerender.py`.
      Vista previa del costo y protección de líneas terminadas.
- [x] **Diccionario de pronunciación** — `studio/pronunciation.py`.
      Reglas por proyecto, alias y fonemas, importar/exportar lexicón.
      Se aplica al generar (campo `spokenText`), API, CLI, MCP y modal en la UI.
- [x] **Etiquetas de voz sintética y cumplimiento** — `studio/compliance.py`.
      Metadatos y aviso de voz sintética en la exportación.
      Aviso por proyecto, `compliance.json`, aviso TXT, etiquetas ID3/ffmpeg,
      API, CLI, MCP y tarjeta en el inspector del proyecto.

## Fase 3 — Extras

- [x] **Lanzador con API y Studio** — `scripts/`.
      El ejecutable del Escritorio también enciende la API y abre el Studio.
      `scripts/launch-aibook.ps1` + `AIbook-Studio.cmd` + `ZONOS3-AIbook.cmd`:
      inicia ZONOS3 si falta, API (:8787) y frontend (:5173), abre el Studio y
      permite detenerlos con `-Stop`.

## Notas de diseño

- Audio compartido entre proyectos: un archivo WAV puede usarse en varios
  clips. Solo se borra cuando ningún proyecto lo referencia.
- El historial guarda como máximo 60 revisiones por proyecto.
- Las operaciones nuevas deben exponerse en API, CLI, MCP y UI cuando aplique.
