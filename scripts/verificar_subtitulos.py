#!/usr/bin/env python3
"""Verifica transcripciones contra los subtítulos de su video de YouTube y lleva el REGISTRO
de verificación (data/verificacion.json). La compilación del sitio falla si una transcripción
publicada no está en el registro o si cambió desde que se verificó.

Qué se comprueba (criterios acordados el 2026-11-29):
  1. Coincidencia: % de secuencias de 3 palabras del texto que aparecen en los subtítulos.
     Un texto de otro video da 0–5 %; uno correcto, 60–97 %.  Mínimo: 50 %.
  2. Completitud: palabras del texto / palabras de los subtítulos.
     Total ≥ 0,80 y cada tramo de 10 min ≥ 0,60 (detecta resúmenes hechos por IA).

Uso (en la raíz del repositorio; requiere yt-dlp instalado: brew install yt-dlp):
    python3 scripts/verificar_subtitulos.py ID [ID ...]       # verifica y registra esas
    python3 scripts/verificar_subtitulos.py --todas           # todas las de data/transcripciones
    python3 scripts/verificar_subtitulos.py --cache CARPETA … # usa subtítulos ya descargados (.vtt)
    python3 scripts/verificar_subtitulos.py --revisar         # solo compara el registro con los archivos

YouTube bloquea las descargas desde servidores (GitHub Actions): este paso se hace en local.
Descarga de uno en uno con pausa; en lote, YouTube responde «HTTP 429» o «not a bot».
"""
import glob, hashlib, json, os, re, subprocess, sys, tempfile, time, unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
REGISTRO = RAIZ / "data" / "verificacion.json"
MIN_COINCIDENCIA, MIN_TOTAL, MIN_TRAMO, TRAMO = 50, 0.80, 0.60, 600


def huella(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def palabras(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-zñ]{4,}", s)


def cues(vtt):
    """[(segundo, línea)] sin las repeticiones típicas de los subtítulos automáticos."""
    out, t, vistos = [], None, set()
    for l in open(vtt, encoding="utf-8"):
        m = re.match(r"(\d+):(\d+):(\d+)\.\d+ -->", l)
        if m:
            t = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]); continue
        l = re.sub(r"<[^>]*>", "", l).strip()
        if t is not None and l and "-->" not in l and l not in vistos:
            vistos.add(l); out.append((t, l))
    return out


def lineas(txt):
    """[(segundo, texto sin marca de hablante)] de una transcripción."""
    out = []
    for l in open(txt, encoding="utf-8-sig"):
        m = re.match(r"\s*\[(\d+):(\d{2})(?::(\d{2}))?\]\s*(?:>>[^:\n]{0,60}:)?\s*(.*)", l)
        if m:
            s = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m[3] else int(m[1]) * 60 + int(m[2])
            out.append((s, m[4]))
    return out


def medir(txt, vtt):
    tri = lambda w: {tuple(w[k:k + 3]) for k in range(len(w) - 2)}
    L, C = lineas(txt), cues(vtt)
    A, B = tri([w for _, x in L for w in palabras(x)]), tri([w for _, x in C for w in palabras(x)])
    coincidencia = round(100 * len(A & B) / max(1, len(A)))
    pt, ps = {}, {}
    for s, x in L: pt[s // TRAMO] = pt.get(s // TRAMO, 0) + len(palabras(x))
    for s, x in C: ps[s // TRAMO] = ps.get(s // TRAMO, 0) + len(palabras(x))
    tramos = {k: round(pt.get(k, 0) / ps[k], 2) for k in sorted(ps) if ps[k] > 50}
    total = round(sum(pt.values()) / max(1, sum(ps.values())), 2)
    return {"coincidencia": coincidencia, "total": total, "peor_tramo": min(tramos.values()) if tramos else 0.0,
            "tramos": {f"{k * 10}": v for k, v in tramos.items()}}


def subtitulos(vid, cache):
    """Ruta(s) .vtt del video: de la caché o descargados con yt-dlp (idioma original)."""
    hay = glob.glob(os.path.join(cache, glob.escape(vid) + ".*.vtt"))
    if hay: return hay
    r = None
    for _ in range(3):
        r = subprocess.run(["yt-dlp", "-q", "--no-warnings", "--skip-download", "--write-auto-subs",
                            "--sub-langs", "es-orig,en-orig", "--sub-format", "vtt",
                            "-o", os.path.join(cache, "%(id)s.%(ext)s"), "--", vid], capture_output=True, text=True)
        hay = glob.glob(os.path.join(cache, glob.escape(vid) + ".*.vtt"))
        if hay: return hay
        time.sleep(60 if "429" in r.stderr else 5)
    sys.exit(f"{vid}: no se pudieron descargar los subtítulos.\n{r.stderr[-300:] if r else ''}")


def main():
    args = sys.argv[1:]
    registro = json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else {}
    if args == ["--revisar"]:
        malos = [p.stem for p in sorted(TRANSCRIPCIONES.glob("*.txt"))
                 if registro.get(p.stem, {}).get("sha256") != huella(p)]
        print("Todas las transcripciones están verificadas y sin cambios." if not malos else
              "Sin verificar o modificadas desde su verificación: " + ", ".join(malos))
        sys.exit(1 if malos else 0)
    cache = None
    if "--cache" in args:
        k = args.index("--cache"); cache = args[k + 1]; del args[k:k + 2]
    cache = cache or tempfile.mkdtemp(prefix="subtitulos_")
    ids = [p.stem for p in sorted(TRANSCRIPCIONES.glob("*.txt"))] if args == ["--todas"] else args
    if not ids: sys.exit(__doc__)
    fallas = 0
    for n, vid in enumerate(ids, 1):
        txt = TRANSCRIPCIONES / f"{vid}.txt"
        if not txt.exists(): print(f"✗ {vid}: no existe {txt.relative_to(RAIZ)}"); fallas += 1; continue
        # Se elige la pista de subtítulos que más coincide (algunos videos traen es-orig y en-orig).
        m = max((dict(medir(txt, v), subtitulos=Path(v).name.split(".")[1]) for v in subtitulos(vid, cache)),
                key=lambda x: x["coincidencia"])
        ok = m["coincidencia"] >= MIN_COINCIDENCIA and m["total"] >= MIN_TOTAL and m["peor_tramo"] >= MIN_TRAMO
        estado = "✓" if ok else "✗"
        print(f"{estado} {vid}: coincidencia {m['coincidencia']} % · total {m['total']} · peor tramo {m['peor_tramo']}")
        if ok:
            registro[vid] = {"sha256": huella(txt), "fecha": date.today().isoformat(), **m}
        else:
            fallas += 1
            registro.pop(vid, None)
            if m["coincidencia"] < MIN_COINCIDENCIA: print("   → El texto no parece ser de este video (¿ID equivocado?).")
            else: print("   → Faltan partes de lo dicho (¿resumida?). Tramos:", m["tramos"])
        if n < len(ids) and not glob.glob(os.path.join(cache, glob.escape(ids[n]) + ".*.vtt")): time.sleep(3)
    REGISTRO.write_text(json.dumps(dict(sorted(registro.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\n{len(ids) - fallas} verificadas y registradas · {fallas} no pasan · registro: {REGISTRO.relative_to(RAIZ)}")
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
