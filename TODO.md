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
- [ ] **Preflight ACX y validaciones de exportación** — `studio/preflight.py`.
      RMS, picos, piso de ruido, frecuencia de muestreo, duración, tono de sala,
      consistencia mono/estéreo. Estados por capítulo.
- [ ] **Capítulos y exportación de paquete** — `studio/chapters.py`.
      Detección de capítulos, M4B y MP3 por capítulo, ID3 CHAP/CTOC y
      `chapters.json`.
- [ ] **Ducking de música bajo la voz** — `studio/ducking.py`.
      Baja la música cuando hay diálogo. Usa el pipeline de render.
- [ ] **QA texto contra audio (WER)** — `studio/qa.py`.
      Detecta líneas truncadas o saltadas. Reintentos automáticos y mejores
      tomas.
- [ ] **Importar EPUB/DOCX con capítulos y reparto** — `studio/importers/`.
      Detecta capítulos y personajes. Propone elenco.

## Fase 2 — Flujos de trabajo

- [ ] **Historial de tomas con comparación A/B** — `studio/takes.py`.
      Guardar tomas por línea, escuchar y fijar una.
- [ ] **Regenerar solo líneas cambiadas y bloquear clips** — `studio/rerender.py`.
      Vista previa del costo y protección de líneas terminadas.
- [ ] **Diccionario de pronunciación** — `studio/pronunciation.py`.
      Reglas por proyecto, alias y fonemas, importar/exportar lexicón.
- [ ] **Etiquetas de voz sintética y cumplimiento** — `studio/compliance.py`.
      Metadatos y aviso de voz sintética en la exportación.

## Fase 3 — Extras

- [ ] **Lanzador con API y Studio** — `scripts/`.
      El ejecutable del Escritorio también enciende la API y abre el Studio.

## Notas de diseño

- Audio compartido entre proyectos: un archivo WAV puede usarse en varios
  clips. Solo se borra cuando ningún proyecto lo referencia.
- El historial guarda como máximo 60 revisiones por proyecto.
- Las operaciones nuevas deben exponerse en API, CLI, MCP y UI cuando aplique.
