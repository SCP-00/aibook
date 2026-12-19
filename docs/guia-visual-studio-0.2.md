# Guía visual de AIbook Studio 0.2

Capturas de la versión 0.2.0 con el guion original [La última señal](../examples/studio-0.2/faro.json). Los recuadros numerados indican qué control usar; los cuadros del lateral explican su función. En el móvil, toca una imagen para ampliarla.

[Volver al tutorial paso a paso](tutorial-studio-0.2.md) · [Descargar los guiones de ejemplo](../examples/studio-0.2)

## 1. Biblioteca

Crea un libro, importa material o reabre un proyecto guardado.

![Biblioteca: importar material, crear un proyecto y abrir un libro guardado.](screenshots/studio-0.2/01-biblioteca.png)

## 2. Importación

Importa un EPUB o DOCX, o pega texto o JSON. El ejemplo `faro.json` incluye un personaje y tres intervenciones de prueba.

![Importación: selector de archivo EPUB o DOCX y botón para importar el texto o JSON pegado.](screenshots/studio-0.2/09-importar.png)

## 3. Guion

Selecciona una intervención para editarla. Puedes generar una frase, una selección o un capítulo, y revisar cada resultado sin salir del guion.

![Guion: selección de una intervención, generación de audio e historial de tomas.](screenshots/studio-0.2/02-guion.png)

### Pausar y continuar

Pulsa **Pausar tras esta frase**. Studio termina la intervención en curso antes de detenerse. **Reanudar** procesa las pendientes. Si descartas la cola se mantienen las tomas ya generadas.

![Cola en pausa con una frase lista, dos pendientes y los controles para reanudar o descartar.](screenshots/studio-0.2/14-cola.png)

## 4. Tomas A/B

En una intervención, abre **Tomas A/B**. Escucha las versiones sin cambiar la selección. Pulsa **Usar toma** en la que quieras exportar.

![Tomas A/B: reproductor de una toma y botón Usar toma 2; escuchar y elegir son acciones distintas.](screenshots/studio-0.2/03-tomas.png)

## 5. Inspector de una frase

Abre **Ajustes** para ajustar el volumen, la velocidad, los recortes y los fundidos. Vuelve a **Guion** para continuar la revisión.

![Inspector de una frase: volumen, velocidad y pestaña para volver al guion.](screenshots/studio-0.2/04-ajustes.png)

## 6. Personajes

Define una voz por personaje y usa **Aplicar a sus líneas** para propagar el ajuste. La guía de voz sirve de referencia para las sugerencias de dirección.

![Personajes: crear una ficha, seleccionar voz y aplicar el ajuste a sus intervenciones.](screenshots/studio-0.2/05-personajes.png)

## 7. Mezcla

Organiza el diálogo, el ambiente, la música y los efectos en la línea de tiempo. Usa **Capítulo** para separar secciones y **Lector** para revisar el texto.

![Mezcla: pistas de audio, control de capítulos y acceso al lector.](screenshots/studio-0.2/06-mezcla.png)

## 8. Lector

Navega entre líneas o usa **Editar frase** para volver al guion. Para sincronizar el texto por tiempo con la mezcla, renderízala primero.

![Lector: texto y personajes, con controles para revisar la línea siguiente.](screenshots/studio-0.2/07-lector.png)

## 9. Pronunciación

Añade reglas o alias para nombres, siglas y términos difíciles sin cambiar el texto visible del guion.

![Diccionario de pronunciación: título del panel y control Añadir regla.](screenshots/studio-0.2/10-pronunciacion.png)

## 10. Exportación

Usa **Verificar** para detectar audio faltante. Después puedes crear WAV, preparar el paquete M4B/MP3 o exportar subtítulos.

![Exportación: verificar el proyecto, revisar calidad de voz y crear un WAV o paquete por capítulos.](screenshots/studio-0.2/08-exportar.png)

## 11. Calidad de voz

Revisa las advertencias de texto contra audio. **Ir a línea** lleva a la intervención que necesita atención. Un aviso ayuda a orientar la escucha; no sustituye la revisión del audio.

![Calidad de voz: resultados del análisis de texto contra audio y acceso a la línea marcada.](screenshots/studio-0.2/11-calidad.png)

## 12. Validación ACX

Consulta la validación de nivel, pico y silencios. Es una ayuda editorial, no una garantía de aceptación externa.

![Validación ACX: panel de comprobación de la mezcla antes de publicar.](screenshots/studio-0.2/12-acx.png)

## 13. Herramientas del proyecto

En **Herramientas**, encontrarás accesos a la importación, al proyecto de demostración y a controles avanzados para renderizar y revisar.

![Barra de herramientas: importar material y acceder a la revisión de texto contra audio.](screenshots/studio-0.2/13-herramientas.png)
