# Pruebas de voz y tomas de Studio 0.2.0

## Qué fallaba

Al guardar una toma, la copia del audio quedaba en disco pero los metadatos volvían a apuntar al WAV mutable de la línea. Además, con igual frase, semilla, voz y velocidad, las dos etiquetas de intención podían producir bytes idénticos. Studio conserva ahora la copia individual, calcula su SHA-256 y usa ritmos distintos para preocupación y curiosidad. Para versiones anteriores busca la copia por ID y marca los originales sin verificar cuando falta.

## Comprobación con el lanzador de Windows

Proyecto temporal, Ximena en español, semilla 42, «¿Estás seguro de eso?». Antes de corregir el problema ambas respuestas tenían el mismo SHA-256. Tras la corrección se obtuvieron estos resultados.

| Intención | ID | SHA-256 del WAV | Duración | LUFS de entrada |
|---|---|---|---:|---:|
| Preocupación | take_58433789 | 7a229d28331cb93009310c18ba3969662063b0c5347a93a9eddafcb67e131a27 | 1,47 s | −16,03 |
| Curiosidad | take_f8c758d5 | 75ee3380024e21df1b2a5ced439ffbb170d40e005fd358b199aa44c131bf9dfe | 1,20 s | −19,11 |

Se escucharon los botones de ambas tomas, se eligió la primera y se cerraron la pestaña, la API y el frontend. Tras volver a abrir el ejecutable, la captura de salida del sistema registró las dos señales en el orden solicitado. Los máximos de correlación con los WAV aparecieron a 0,13 y 3,99 segundos (0,615 y 0,608). La captura del sistema contiene procesamiento adicional. La comparación directa del WAV exportado con la toma activa dio 0,99999998 frente a 0,0114 con la otra. Al invertir la selección y volver a exportar, la segunda también superó 0,9999999. Estos valores verifican la separación y selección. No demuestran que un oyente identifique correctamente la emoción.

## Comparación de motores

RTX 3050 Laptop de 6 GiB. Referencia sintética local generada con Ximena leyendo «La luz de la mañana iluminaba el camino junto al río». Ambos motores recibieron el mismo WAV y transcripción. Se descartó un calentamiento con «Buenas noches» y se sintetizaron individualmente las tres frases de [La última señal](../examples/studio-0.2/faro.json), en español a velocidad normal sin ajustes de intención. Semilla inicial 42. Se usó [ZONOS3-Mini Q8_0](https://huggingface.co/ggml-org/ZONOS3-Mini-GGUF) con llama.cpp Vulkan y [Qwen3-TTS 0.6B Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base) con PyTorch 2.8 CUDA, BF16 y SDPA.

| Medición | ZONOS3 | Qwen3-TTS |
|---|---:|---:|
| Segundos por frase en orden | 0,789 / 0,901 / 1,057 | 5,751 / 7,174 / 8,362 |
| Media hasta escribir el WAV | 0,916 s | 7,096 s |
| RTF global (tiempo / audio) | 0,375 | 2,441 |
| Pico GPU total observado | 3359 MiB | 3281 MiB |
| LUFS antes de ajustar | −24,57 / −24,74 / −16,10 | −19,75 / −19,35 / −22,07 |
| Similitud media con referencia | 0,972 | 0,980 |
| Similitud media entre frases | 0,977 | 0,988 |

La medición incluye el transporte local para ZONOS3. Qwen reutilizó el condicionamiento preparado. Se excluyó la carga inicial del tiempo por frase. La memoria se muestreó con nvidia-smi cada 100 ms para toda la GPU, incluidos escritorio y otros procesos. PyTorch registró 2335 MiB de asignación máxima propia. La similitud usa el coseno de vectores de hablante del codificador de Qwen, que puede favorecer a ese motor. Tres frases y una sola voz no bastan para clasificar naturalidad o estabilidad en un capítulo. ZONOS3 sigue como motor de Studio por velocidad.

## Qué se puede controlar

La variación existe ya en la salida del motor con idéntico referente. La prosodia y el texto cambian entre líneas. Cambiar la referencia, la velocidad, la ganancia de pista o el volumen de una intención también altera el resultado. El estudio evita cambiar silenciosamente al banco si falta la referencia y aplica una sola ganancia por frase antes de los controles de mezcla. Busca −20 LUFS con corrección de hasta 8 dB y prioridad al techo de muestra de −3 dBFS. Las seis frases alcanzaron el objetivo con picos entre −6,62 y −3,43 dBFS. Esto conserva los contrastes internos y deja intactas tomas anteriores. No corrige una caída dentro de una misma frase ni garantiza un límite de pico verdadero tras codificar.

[Ollama](https://docs.ollama.com/api/generate) dirige con Qwen3 1.7B Q4 local en CPU. Al cambiar la guía explícita del mismo personaje, propuso preocupación y curiosidad respectivamente. En caliente tardó 1,35 y 1,38 s. El modelo propone una intención y una pausa. La voz y el timbre dependen de ZONOS3. El comportamiento de respaldo se prueba con el modelo desactivado.
