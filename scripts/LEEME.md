# Herramientas de mantenimiento

Instrucciones técnicas para quien mantiene el sitio. El proceso se describe en el `README.md` de la raíz.
Todo se corre desde la raíz del repositorio, con Python 3, Node 26 (LTS) y
[yt-dlp](https://github.com/yt-dlp/yt-dlp) (para descargar subtítulos).

## Publicar una transcripción nueva o rescatada de `excluidas/`

```
python3 scripts/verificar_final.py              # formato, con las reglas del sitio: debe dar 0 errores
python3 scripts/verificar_subtitulos.py ID      # comparación con los subtítulos de su video → registro
python3 scripts/metadatos.py --descargar        # fichas desde la hoja de cálculo: debe dar 0 errores
cd web && npm ci && npm run build && npm run preview   # revisar en http://localhost:4321/CAR/
```

Luego, Pull Request con el `.txt`, `data/metadatos.json` y `data/verificacion.json`.

## Criterios de la verificación (`verificar_subtitulos.py`)

- **Coincidencia** con los subtítulos de su video ≥ 50 %. Un texto de otro video da cerca de 0 %.
- **Completitud**: palabras del texto / palabras dichas ≥ 0,80 en total y ≥ 0,60 en cada tramo de
  10 minutos. Detecta transcripciones que una IA resumió.
- Si pasa, se anota en `data/verificacion.json` con la huella (SHA-256) del archivo. La compilación
  falla si un archivo publicado no está en el registro o cambió después de verificarse.
- YouTube bloquea descargas desde servidores (GitHub Actions): este paso se hace en local, de un
  video a la vez. En lote, YouTube responde «HTTP 429».

## Otras herramientas

| Script | Para qué |
|---|---|
| `metadatos.py` | Valida la hoja de cálculo y genera `data/metadatos.json`. `--borrador` escribe aunque haya errores, solo para probar en local (GitHub rechaza un borrador). |
| `alinear.py` | Da tiempos finos a una transcripción con párrafos muy largos o tiempos desfasados, alineándola con los subtítulos (`--retiempo` recalcula todos). No cambia el texto. |
| `reparar_lineas.py` | Separa tiempos que quedaron dentro de una línea y une a la línea anterior los párrafos sin tiempo. No cambia el texto. |
| `normalizar_etiquetas.py` | Unifica etiquetas de hablante (público → Participante N; quita cargos y «(nombre desconocido)»). Solo cambia etiquetas. |
| `marcar_hablantes.py` | Agrega `>>` a líneas `[t] Nombre:` que lo omitieron. |

## Formato de una transcripción

```
[00:22] >> Nombre Apellido: Primera línea de su turno.
[00:31] Las siguientes líneas del mismo turno llevan solo el tiempo.
[01:05] >> Participante 1: Las personas del público sin nombre: Participante 1, 2…
```

- Cada línea empieza con su tiempo (`[mm:ss]` o `[h:mm:ss]`) y los tiempos no retroceden.
  Una línea sin tiempo no se publica.
- `>> Nombre:` solo cuando cambia quien habla. Moderadores sin nombre: `Moderador`, `Moderadora` o `Moderador/a`.
- Sin `[?]`, sin nombres con `?`, sin restos de IA (`[cite: N]`, `**negritas**`, «Aquí tienes…»).
