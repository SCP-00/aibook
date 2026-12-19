# Tu primer audiolibro con AIbook Studio 0.2

[Abre la guía visual de Studio 0.2](guia-visual-studio-0.2.md) para localizar cada control en las capturas anotadas.

Vas a importar tres frases, grabar dos versiones de la primera y elegir cuál se escucha en el libro. Si actualizas una instalación anterior, cierra Studio y copia el directorio completo `studio/data` o el configurado en `STUDIO_DATA_DIR`. El JSON de un libro por sí solo deja fuera el audio.

## Preparar Windows

Usa Python 3.11 y Node 22. Desde la raíz del repositorio, ejecuta en PowerShell una vez por instalación.

~~~powershell
python -m venv .venv-studio
.venv-studio/Scripts/python.exe -m pip install -r studio/requirements.txt
npm.cmd ci --prefix qwen3-tts-frontend
~~~

Necesitas una versión de llama.cpp con soporte de ZONOS3 y los archivos de [ZONOS3-Mini GGUF](https://huggingface.co/ggml-org/ZONOS3-Mini-GGUF). Si ya tienes el motor en el puerto 9931, omite este paso. Para reproducir la configuración de prueba con Vulkan, inicia otra terminal en la carpeta de los modelos con `llama` en el PATH.

~~~powershell
llama serve -m ZONOS3-Mini-Q8_0.gguf -mm mmproj-ZONOS3-Mini-F32.gguf --host 127.0.0.1 --port 9931 --tts-lang es -c 8192 -np 1 -dev Vulkan0 -ngl 99 --mmproj-offload
~~~

Abre **AIbook Studio.exe** si lo tienes compilado o haz doble clic en **scripts/AIbook-Studio.cmd**. Ambos usan el mismo lanzador. También puedes indicar la ruta de tu script de inicio mediante `AIBOOK_ZONOS_SCRIPT`. Abre [Studio local](http://127.0.0.1:5173/studio). Mantén estos servicios en tu equipo porque la API local carece de autenticación.

## Comparar y elegir

1. En **Biblioteca → Importar libro o pegar texto**, pega el contenido completo de [faro.json](../examples/studio-0.2/faro.json) y pulsa **Importar texto o JSON**. Para empezar con texto sencillo también puedes pegar [estacion.txt](../examples/studio-0.2/estacion.txt).
2. En **Personajes**, revisa la voz y la guía de Luz. Si cambias la voz del banco, usa **Aplicar a sus líneas** para actualizar las intervenciones desbloqueadas. Si usas una referencia, mantén el mismo WAV autorizado y su transcripción. Si falta el archivo, vuelve a cargarlo o pulsa **Volver al banco**.
3. En **Guion**, selecciona «¿Estás seguro de eso?». Elige **Preocupación** y pulsa **Generar**. Cambia a **Curiosidad** y pulsa **Regenerar**. Los ajustes cambian el ritmo. La capacidad expresiva depende del sintetizador.
4. Abre **Tomas A/B** y escucha las dos. Compara el volumen antes y después del ajuste en LUFS. Pulsa **Usar toma 1**, escucha la segunda y vuelve a abrir el proyecto. La marca **Activa** debe seguir en la primera. La escucha de prueba deja la selección intacta.
5. Genera las demás líneas. Antes de exportar, revisa las pausas y los cruces en **Mezcla**. Puedes usar **Ajustar tiempos** tras generar. En **Exportar** resuelve los avisos y pulsa **Crear WAV**. Un borrador permite revisar material incompleto. Para distribuir el libro revisa también el paquete MP3 y M4B.

### Escucha y selección

![Dos tomas de la misma pregunta. Escuchar permite comparar y Usar toma fija el audio del libro.](screenshots/studio-0.2/03-tomas.png)

Si una toma anterior indica **Original sin verificar**, comprueba el sonido antes de usarla. Studio busca la copia por ID. Si esa copia falta y el WAV compartido se sobrescribió, solo una copia de seguridad puede recuperar el original.

### Interrumpir el trabajo y exportar

Pulsa **Pausar tras esta frase** para terminar la línea en curso. Al volver, pulsa **Reanudar**. El tiempo restante se estima a partir de las líneas que ya terminaron.

![Cola de generación en pausa con progreso, botón Reanudar y opción de descartar pendientes.](screenshots/studio-0.2/14-cola.png)

Tras completar las frases, abre **Exportar** y pulsa **Verificar**. Si ves líneas pendientes, vuelve a Guion antes de crear la mezcla final.

![Panel de exportación con la verificación del libro y los controles para crear el WAV.](screenshots/studio-0.2/08-exportar.png)

## Dirección opcional con Ollama

Instala [Ollama para Windows](https://docs.ollama.com/windows) y usa un modelo local compatible con [salida estructurada](https://docs.ollama.com/capabilities/structured-outputs). Puedes [importar un GGUF](https://docs.ollama.com/import). Con Ollama en 127.0.0.1 y el puerto 11434, define `AIBOOK_OLLAMA_MODEL` con el nombre de un modelo de `ollama list` antes de arrancar Studio. Para inicio automático puedes guardar un archivo local en `%LOCALAPPDATA%\AIbook\direction.json` con las claves `model` y `ollama` (ruta absoluta del ejecutable oficial). La variable de entorno tiene prioridad.

En **Guion → Sugerir** revisa el origen y la pausa antes de pulsar **Aplicar**. Se envían la guía, el nombre, la frase y el contexto próximo al director local. Si no responde, verás **Reglas locales**. ZONOS3 genera el audio. El director no recibe el WAV.

[Más funciones](../studio/README.md) · [Mediciones y límites](pruebas-studio-0.2.md)
