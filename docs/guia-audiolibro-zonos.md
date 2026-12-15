# Generador de audiolibros — instrucciones, pensamientos y reglas Wattpad

Esta carpeta contiene un audiolibro de prueba real generado con **ZONOS3-Mini** (llama.cpp local, `http://127.0.0.1:9931`) y el guion para reproducirlo o cambiarlo.

| Archivo | Qué es |
|---|---|
| `fiesta-tech-tokyo.json` | Guion estructurado: personajes, voces, líneas y fondo japonés. |
| `historia.md` | La misma historia en formato de lectura Wattpad. |
| `generar_audiolibro.py` | Generador: llama a ZONOS3, caching de segmentos, mezcla fondo y escribe WAV + SRT. |
| `salida/audiolibro.wav` | Audiolibro final (44.1 kHz, mono, 16-bit). |
| `salida/fondo_japones.wav` | Solo la pista de fondo japonés, aislada. |
| `salida/segmentos/` | Un WAV por línea; se reutilizan si repites la generación. |
| `salida/guion_tiempos.md` y `salida/guion.srt` | Tiempos por línea y subtítulos. |

---

## 1. Cómo generar el audiolibro (ZONOS3 real)

### Requisitos
1. Servidor ZONOS3-Mini arrancado:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\andyh\Documents\Projects\TTS\scripts\start-zonos.ps1"
# espera a que http://127.0.0.1:9931/health devuelva {"status":"ok"}
```

2. Python con `requests` y `numpy` (el venv de `TTS\alex-core` ya las tiene).

### Generar

```bash
python generar_audiolibro.py --guion fiesta-tech-tokyo.json --salida salida
```

- `--no-cache` regenera todos los segmentos aunque existan.
- `--url` cambia el endpoint (por defecto `ZONOS_URL` o `http://127.0.0.1:9931/tts`).
- Si el servidor está cargado, la primera línea tarda ~20 s (carga del modelo); las siguientes ~2–4 s.
- Salida: `salida/audiolibro.wav`, `salida/guion.srt`, `salida/guion_tiempos.md`.

### Estructura del guion JSON

```json
{
  "titulo": "…",
  "pausa_misma_voz": 0.30,
  "pausa_cambio_voz": 0.55,
  "personajes": {
    "mateo": { "nombre": "Mateo", "voz": "Wyatt_en-American_M_1", "lang": "en", "speed": 1.0, "gain": 1.0 }
  },
  "fondo": [
    { "personaje": "evento", "texto": "みなさん…", "posicion": 0.42 }
  ],
  "lineas": [
    { "tipo": "narracion",   "personaje": "narradora", "texto": "…" },
    { "tipo": "dialogo",     "personaje": "mateo",     "texto": "…" },
    { "tipo": "pensamiento", "personaje": "mateo",     "texto": "…" }
  ]
}
```

- `posicion` en `fondo`: 0.0 = inicio del audiolibro, 1.0 = final. El fondo se mezcla por debajo con su `gain` (0.16 = volumen bajo).
- `tipo: "pensamiento"` aplica automáticamente velocidad ×0.90, volumen ×0.72 y pausa de 0.22 s.
- Los segmentos se cachean por voz + idioma + velocidad + texto (hash SHA-1). Cambiar un personaje o una línea solo regenera lo afectado.

---

## 2. Cómo usar el generador de audiolibros web (Qwen3 TTS Audiobook Studio)

El repositorio `aibook` es la interfaz completa (FastAPI + React) para libros largos (EPUB/TXT) con análisis de personajes por LLM. Este ejemplo corto se generó con el script de la sección 1, pero la app sirve para el mismo flujo:

1. **Backend**
   ```bash
   cd qwen3-tts-backend
   cp .env.example .env
   # edita .env: SECRET_KEY (obligatorio, no el valor por defecto),
   # MODEL_BASE_PATH apuntando a una carpeta existente
   # (por ejemplo ../../../TTS/models) y DEFAULT_BACKEND=zonos
   # para usar el servidor ZONOS3 local (ZONOS_URL=http://127.0.0.1:9931)
   pip install -r requirements.txt
   uvicorn main:app --port 8000
   ```
   Con `DEFAULT_BACKEND=zonos`, el backend no carga modelos en la GPU: cada segmento se pide al servidor ZONOS3 (`ZonosTTSBackend` en `core/tts_service.py`). Voces: ver `ZONOS /props` (27 voces).
   Primer arranque crea el usuario `admin` / `admin123456` (cámbialo al entrar).

2. **Frontend**
   ```bash
   cd qwen3-tts-frontend && npm install && npm run dev
   ```
   Abre `http://localhost:5173/audiobook` e inicia sesión.

3. **Flujo dentro de la app**
   1. **Nuevo proyecto**: sube un EPUB o TXT (en este ejemplo, usa `historia.md`).
   2. **Analizar**: el LLM extrae personajes y capítulos, y genera una vista previa de voz por personaje.
   3. **Revisar personajes**: corrige nombre, género y voz asignada. Aquí se mapea cada personaje a una voz ZONOS (`Ximena_es_F_1`, `Wyatt_en-American_M_1`, etc.).
   4. **Confirmar** el reparto y parsear los capítulos.
   5. **Generar** capítulo por capítulo (se puede reanudar; los segmentos ya generados se conservan).
   6. **Descargar** el WAV final o los segmentos.

   Nota: la app usa un LLM configurado en Ajustes para extraer personajes; sin él, asigna las voces manualmente.

---

## 3. Mecánica de pensamientos

Los pensamientos son la voz interna del personaje. En Wattpad se marcan en cursiva; en el audio se distinguen por cómo suenan, no por una etiqueta.

Reglas de escritura:
1. **Marca visual:** en el texto van entre asteriscos (`*…*`) o en cursiva. Nunca con raya de diálogo.
2. **Una idea por pensamiento.** Máximo 2 frases. Si hay más, se parte en dos.
3. **Voz y sonido:** el narrador TTS usa la misma voz del personaje, pero habla más lento (×0.90), más bajo (×0.72) y con una pausa de 0.22 s antes y después. Esto se aplica automáticamente con `"tipo": "pensamiento"`.
4. **No abusar:** como máximo un pensamiento por cada 2–3 líneas de diálogo/narración. Si todos piensan todo el tiempo, el oyente se pierde.
5. **Pensamiento ≠ narración:** la narración describe lo que se ve; el pensamiento dice lo que el personaje cree o teme. No mezclar ambos en la misma línea.
6. **Función narrativa:** cada pensamiento debe revelar algo que el diálogo oculta (un miedo, un plan, una mentira, una atracción).
7. **Consistencia:** el pensamiento siempre pertenece al personaje que lo "piensa"; no se puede saltar a la cabeza de otro sin narración o cambio de escena claro.
8. **Nunca dentro de una frase hablada:** si el personaje dice y piensa, son dos líneas separadas.

---

## 4. Reglas tipo Wattpad (para el texto y el guion)

1. **Gancho en la primera línea.** La primera frase presenta lugar, hora y conflicto (aquí: "Shibuya, Tokyo, viernes, 23:47…").
2. **Capítulos o escenas cortas.** 3 escenas de ~10 líneas cada una; cada escena termina con un giro o pregunta.
3. **Diálogos con raya (—), no con comillas.** Cada cambio de hablante empieza en línea nueva.
4. **Etiquetas claras de hablante en el guion.** En el JSON el hablante va en `personaje`; en la lectura se entiende por la raya y el contexto.
5. **Primera/tercera persona estable.** Aquí: tercera persona cinematográfica + pensamientos en primera persona del personaje.
6. **Pensamientos en cursiva, narración normal, diálogo con raya.** Tres formatos, nunca mezclados en la misma línea.
7. **Final abierto o cliffhanger.** La última línea plantea una pregunta o promete continuación ("Continuará…").
8. **Sin notas de autora dentro de la narración.** Si hay avisos (contenido, advertencias), van aparte, antes de la historia.
9. **Frases cortas y sensoriales.** Máximo ~25 palabras por línea hablada; una imagen concreta por frase (luces, música, robot del ramen).
10. **Personajes con muletilla propia.** Mateo: "bro/no cap"; Don Héctor: "mijo"; Anya: "blin/da/nyet"; Val: "¡Wepa!/Ay, Dios". Ayuda a distinguir voces al escuchar.
11. **Consistencia de nombres y apodos.** Un personaje = un nombre en todo el texto.
12. **Ritmo:** alternar narración, diálogo y pensamiento; no encadenar más de 3 diálogos seguidos sin una acción o pensamiento.

---

## 5. Reglas de Spanglish para TTS

- **Frases cortas.** Una idea por línea. El modelo respira mejor con menos de 25 palabras.
- **No mezclar idiomas dentro de una palabra.** Escribe `"un vibe"`, no `"unvaibe"`.
- **Números en palabras:** "veintitrés cuarenta y siete" o "once cuarenta y siete"; evita `23:47` (el modelo lo lee como "veintitrés dos puntos cuarenta y siete").
- **Evitar refranes y palabras raras** que el modelo pueda partir mal. Se probó "¡Ay, Dios!" en lugar de "¡Ay, Dios mío!" porque el TTS lo pronunciaba como "Adiós, mío".
- **Acentos:** escríbelos (á, é, í, ó, ú, ñ). Ayudan a la fonética española.
- **Verificación con Whisper:** transcribe la salida con `faster-whisper` y compara. En la prueba real, el japonés se transcribió exacto; el Spanglish se entendió bien.
- **Idioma de la voz:** cada personaje tiene `lang` fijo (`en` para Mateo/Don Héctor/Anya/Narradora, `es` para Val, `ja` para el fondo). Cambiarlo cambia la pronunciación, no la voz.

---

## 6. Reparto de voces usado (ZONOS3 real, 27 voces disponibles)

| Personaje | Voz ZONOS3 | `lang` | Por qué |
|---|---|---|---|
| Narradora | `Savannah_en-American_F_1` | en | Clara, cercana, buena para narrar. |
| Mateo (joven) | `Wyatt_en-American_M_1` | en | Voz masculina joven, energética. |
| Don Héctor (mayor) | `Thaddeus_en-announcervoice_M_1` | en | Grave y pausada, suena a hombre mayor / locutor. |
| Anya (rusa) | `Imogen_en-British_F_1` | en | ZONOS3 no tiene voz rusa; la británica da acento europeo. |
| Val (latina) | `Ximena_es_F_1` | es | Única voz femenina española; habla inglés con acento natural. |
| Fondo japonés | `Meilin_zh-energetic_F_1` | ja | No hay voz japonesa en la lista; esta voz con `lang=ja` habla japonés correctamente (verificado con Whisper). |

**Voces adicionales disponibles por si cambias el reparto:** `Rodrigo_es_M_1`, `Ethan_en_M_1` (no está en /props actual), `Rupert_en-British_M_1`, `Cillian_en-Irish_M_1`, `Morgana_en-witch_F_1`, `Sakura_en-anime_F_1`, `Willow_en-asrm_F_1`, `Jett_en-energetic_M_1`, `Wolfgang_de_M_1`, `Liesel_de_F_1`, `Gaspard_fr_M_1`, `Ginevra_it_F_1`, `Lorenzo_it_M_1`, `Leonor_pt_F_1`, `Thiago_pt_M_1`, `Haoran_zh-energetic_M_1`, `Meilin_zh-energetic_F_1`, `Minjun_ko_M_1`, `Seoyeon_ko_F_1`, `Ananya_hi_F_1`, `Arjun_hi_M_1`, `Chaitanya_te_M_1`, `Sravya_te_F_1`.

---

## 7. Verificación hecha

- **ZONOS3 real**: servidor `llama serve` b12562 con `ZONOS3-Mini-Q8_0.gguf` + `mmproj-ZONOS3-Mini-F32.gguf` en Vulkan (RTX 3050), `/health` → `{"status":"ok"}`.
- **Pruebas de voz reales**: 6 WAV generados a 44.1 kHz (Spanglish en inglés, en español, y japonés con `lang=ja`). Transcripción con Whisper: japonés exacto (`みなさん、テックナイト東京へようこそ…`) y Spanglish reconocible.
- **Audiolibro de prueba**: `salida/audiolibro.wav` generado con 31 líneas y 3 fondos japoneses; ver `salida/guion_tiempos.md` para duración y tiempos reales.
- **AIbook Studio (nuevo)**: probado en real con ZONOS3 y el demo de 34 clips: carga, reproducción, generación de una línea nueva (6.0 s), render de mezcla, CLI y MCP. Ver `studio/README.md`. La UI antigua de audiobook (FastAPI con torch/EbookLib y LLM) sigue sin probar en este entorno.
