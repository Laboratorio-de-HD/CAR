# Archivo de la Cátedra Alfonso Reyes

Transcripciones de las conferencias, seminarios y conversaciones de la
[Cátedra Alfonso Reyes](https://www.youtube.com/@CatedraAR) del Tecnológico de Monterrey.
Cada transcripción está sincronizada con su video: cualquier frase lleva al momento exacto
en que se dijo, y todo el texto se puede buscar.

**Sitio:** https://laboratorio-de-hd.github.io/CAR/

Es un proyecto del Laboratorio de Humanidades Digitales. Las transcripciones las prepararon y
revisaron estudiantes de la Unidad de Formación *Programación para las Humanidades Digitales*;
sus nombres están en la página de Créditos del sitio y en el historial de este repositorio.

## Para participar

- Si vas a transcribir un video, sigue la [Guía para estudiantes](GUIA_ESTUDIANTES.md)
  y la [Guía de correcciones](Guia_correciones.md).
- Si encuentras un error en una transcripción publicada, repórtalo en
  [Issues](https://github.com/Laboratorio-de-HD/CAR/issues).

## Cómo está organizado

- **`data/transcripciones/`**: las transcripciones publicadas, una por video, nombradas con
  el identificador del video de YouTube.
- **`data/metadatos.json`**: título, tipo, idioma e invitados de cada grabación. Proviene de la
  hoja de cálculo del proyecto; no se edita a mano.
- **`data/verificacion.json`**: registro de que cada transcripción publicada se comparó con su video.
- **`excluidas/`**: transcripciones que todavía no se publican, separadas según el motivo.
  Su `LEEME.txt` explica qué le falta a cada grupo.
- **`web/`**: el sitio. **`scripts/`**: las herramientas de revisión (instrucciones en `scripts/LEEME.md`).

## Cómo llega una transcripción al sitio

Ninguna transcripción se publica sin pasar por estos pasos. El sistema está hecho para que,
si alguno se omite, el sitio simplemente no se actualice.

1. **El texto.** Debe recoger lo dicho completo, en el idioma original, sin resumir ni
   reescribir, y marcar quién habla en cada turno. Solo se publican los invitados como
   participantes; moderadores y público acompañan la transcripción.
2. **Los datos de la grabación.** El video debe estar aprobado en la hoja de cálculo del proyecto
   y tener su ficha completa: título, tipo, idioma e invitados.
3. **La verificación.** Antes de publicarse, cada transcripción se compara con los subtítulos
   de su video para confirmar dos cosas: que corresponde a esa grabación y no a otra, y que
   recoge todo lo dicho, tramo por tramo, sin partes resumidas. Si pasa, queda anotada en el
   registro. Si después alguien la modifica, aunque sea una palabra, hay que volver a verificarla.
4. **La revisión del Pull Request.** Al proponer el cambio, una revisión automática comprueba
   el formato de las transcripciones, que cada una tenga su ficha y su verificación, y que el
   sitio se construya sin errores. Después lo aprueba el responsable del proyecto.
5. **La publicación.** Al aceptarse el cambio, el sitio se actualiza solo. Si algo falla,
   se conserva la versión anterior.

Las transcripciones de `excluidas/` siguen el mismo camino: primero se corrige el motivo por el
que quedaron fuera y luego pasan por los pasos 2 a 5.
