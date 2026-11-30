#!/usr/bin/env python3
"""Revisa los metadatos que llenan los estudiantes en la Google Sheet y los convierte
en data/metadatos.json, que es lo que lee el sitio (el sitio nunca lee de Google).

Uso:
    python3 scripts/metadatos.py --descargar               # descarga las pestañas «metadatos» y «videos»
    python3 scripts/metadatos.py metadatos.csv videos.csv  # o con las dos pestañas ya descargadas en CSV

Pestaña «metadatos»: una fila por grabación, la llenan los estudiantes.
Pestaña «videos»: de ahí salen el título de YouTube, la duración y «¿Debe ser considerado?».

El ID de cada grabación NO lo escriben los estudiantes: viene ya escrito en la columna `id`
de la pestaña «metadatos». Para detectar datos escritos en la fila equivocada,
se comprueba que los invitados de la fila hablen en la transcripción de ese ID.

Sale con código 1 si hay errores; solo escribe metadatos.json cuando no hay ninguno.
"""
import csv, difflib, io, json, re, sys, unicodedata, urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent          # sitio/ (en el repo: la raíz)
TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
SALIDA = RAIZ / "data" / "metadatos.json"
HOJA = "https://docs.google.com/spreadsheets/d/1e0b7f0_LtSSDmdcdIjJPZApOSb8Y_ZTNUvvfDR2x9Nc/export?format=csv&gid="
GID_METADATOS, GID_VIDEOS = "842929124", "0"

AÑO_MIN = 1990
TIPOS = ["conferencia", "seminario", "conversación", "mesa", "presentación de libro",
         "taller", "rueda de prensa", "entrevista", "lectura"]
IDIOMAS = {"es": "es", "español": "es", "espanol": "es", "en": "en", "inglés": "en", "ingles": "en", "english": "en"}
NUEVAS = ["titulo", "tipo", "año", "serie", "sesion", "idioma", "invitados", "moderadores", "equivalencias", "resumen"]
# El año NO es obligatorio ni se muestra: varios estudiantes escribieron el año de subida a YouTube
# en vez del año del evento (decisión 2026-11-28). Los moderadores tampoco: no aparecen en el sitio,
# solo como hablantes dentro de la transcripción.
OBLIGATORIAS = ["titulo", "tipo", "idioma", "invitados"]
# Encabezados alternativos de la hoja (se comparan por el inicio, sin acentos ni mayúsculas)
ALIAS = {"invitados": ["invitados", "participantes"], "moderadores": ["moderadores"]}
# Valores que equivalen a «vacío»
VACIO = {"no", "n/a", "na", "no aplica", "ninguno", "ninguna", "no hay", "(no hay)", "-", "--", "—", "si", "sí",
         "no mencionado", "no se dice su nombre", "(no se dice su nombre)", "desconocido", "unica", "única", "s/f", "sf", "s.f."}
SINONIMOS_TIPO = {"dialogo": "conversación", "conversatorio": "conversación", "conversacion con estudiantes": "conversación",
                  "charla": "conversación", "mesa redonda": "mesa", "mesa de dialogo": "mesa", "panel": "mesa",
                  "presantacion de libro": "presentación de libro", "presentacion del libro": "presentación de libro"}
CARGO = re.compile(r"^(moderador/a|moderadora|moderador|presentador/a|presentadora|presentador|dra?\.?|mtra?\.?|lic\.?|prof\.?|profesora?)\s+", re.I)

HABLANTE = re.compile(r"^\[[\d:]+\]\s*>{2,}\s*([^:\n]{1,40}?)\s*:")
TIEMPO = re.compile(r"^\[(\d+):(\d{2})(?::(\d{2}))?\]")
PARTICIPANTE = re.compile(r"^(participante|participant|público|publico|audience|asistente)( \d{1,2})?$", re.I)
ROL_GENERICO = re.compile(
    r"^(conferencista|presentador|presentadora|presentador/a|ponente|moderador|moderadora|moderador/a|"
    r"entrevistador|entrevistadora|invitado|invitada|hablante|speaker|orador|oradora|voz|desconocid|"
    r"moderator|host|presenter|interviewer|unknown)", re.I)
ES = set("el la los las que de y en es un una por con para no se lo como".split())
EN = set("the and of to is that in it we you this was are for not with".split())


def norm(s):
    """Minúsculas, sin acentos, espacios simples: para comparar nombres y valores."""
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().lower()


def lista(valor):
    return [x.strip() for x in (valor or "").split(";") if x.strip()]


def personas(valor):
    """Lista de nombres tolerante: separa por ; , « y » « e »; quita cargos, puntos finales,
    «Participante N», «y 3 participantes» y valores vacíos; pasa MAYÚSCULAS a Nombre Propio."""
    salida = []
    for x in re.split(r";|,|\s+y\s+|\s+e\s+(?=[A-ZÁÉÍÓÚ])", valor or ""):
        x = re.sub(r"\b\d+\s+participantes?\b|\bparticipantes?\b.*", "", x, flags=re.I)
        x = CARGO.sub("", x.strip()).strip(" .")
        if not x or norm(x) in VACIO or PARTICIPANTE.match(x) or ROL_GENERICO.match(x) or re.fullmatch(r"[\d\W]+", x):
            continue
        if x.isupper():
            x = " ".join(w.capitalize() for w in x.lower().split())
        salida.append(x)
    return salida


def empatar(nombre, hablantes):
    """Etiqueta del texto que corresponde a `nombre` (hoja) cuando no coinciden exacto:
    «Dr. Alan Knight», «Denise Dresser» vs «Denisse Dresser», «Agustín» vs «Agustín Fernández Mallo»."""
    n = " ".join(re.findall(r"\w+", norm(nombre)))
    cand = {" ".join(re.findall(r"\w+", norm(re.sub(r"\(.*?\)", "", h)))): h for h in hablantes if not PARTICIPANTE.match(h) and not ROL_GENERICO.match(h)}
    for k, h in cand.items():                       # contiene el nombre completo («Dr. Alan Knight»)
        if k.endswith(n) or (len(k.split()) >= 2 and n.endswith(k)):
            return h
    ap = n.split()[-1] if n else ""
    mismos = [h for k, h in cand.items() if ap and ap in k.split()]
    if len(mismos) == 1:                            # mismo apellido
        return mismos[0]
    pila = [h for k, h in cand.items() if len(k.split()) == 1 and k == n.split()[0]]
    if len(pila) == 1:                              # solo el nombre de pila
        return pila[0]
    cerca = difflib.get_close_matches(n, list(cand), n=1, cutoff=0.8)
    return cand[cerca[0]] if cerca else None


def leer_transcripcion(ruta):
    hablantes, ultimo, es, en = set(), 0, 0, 0
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        m = HABLANTE.match(linea)
        if m:
            hablantes.add(m.group(1).strip())
        t = TIEMPO.match(linea)
        if t:
            h, mm, ss = (int(t.group(1)), int(t.group(2)), int(t.group(3))) if t.group(3) else (0, int(t.group(1)), int(t.group(2)))
            ultimo = max(ultimo, h * 3600 + mm * 60 + ss)
        for p in re.findall(r"[a-záéíóúñ']+", linea.lower()):
            es += p in ES
            en += p in EN
    idioma = "es" if es > en * 1.5 else "en" if en > es * 1.5 else None
    return {"hablantes": hablantes, "ultimo": ultimo, "idioma": idioma}


def main():
    args = sys.argv[1:]
    borrador = "--borrador" in args          # SOLO para probar el sitio en local: escribe aunque haya errores
    args = [a for a in args if a != "--borrador"]
    if args == ["--descargar"]:
        textos = [urllib.request.urlopen(HOJA + g, timeout=30).read().decode("utf-8-sig") for g in (GID_METADATOS, GID_VIDEOS)]
    elif len(args) == 2:
        textos = [Path(a).read_text(encoding="utf-8-sig") for a in args]
    else:
        sys.exit(__doc__)

    filas = list(csv.DictReader(io.StringIO(textos[0])))
    if not filas:
        sys.exit("La pestaña «metadatos» está vacía.")
    # Pestaña «videos»: id -> (título de YouTube, duración en s, ¿considerado?)
    videos = {}
    for f in csv.DictReader(io.StringIO(textos[1])):
        cv = {norm(c): c for c in f if c}
        consid = next((f[c] for k, c in cv.items() if "debe ser considerado" in k), "")
        dur = (f.get(cv.get("duration", ""), "") or "").strip()
        # El ID se toma de la url: Sheets convierte en #NAME? los ID que empiezan con «-».
        m_url = re.search(r"v=([A-Za-z0-9_-]{11})", f.get(cv.get("url", ""), "") or "")
        vid_v = m_url.group(1) if m_url else (f.get("id") or "").strip()
        videos[vid_v] = (f.get("title", ""), int(float(dur)) if re.fullmatch(r"\d+(\.\d+)?", dur) else 0, norm(consid))
    # Encontrar columnas sin importar mayúsculas ni acentos ("Año", "ano", "Título"…)
    col = {norm(c): c for c in filas[0].keys() if c}
    for clave, prefijos in ALIAS.items():       # «participantes (si son varios…)» -> invitados
        if clave not in col:
            col[clave] = next((c for k, c in col.items() if any(k.startswith(p) for p in prefijos)), None)
            if col[clave] is None:
                del col[clave]
    faltan = [c for c in NUEVAS + ["id", "responsable"] if norm(c) not in col and c not in ("año", "subido")]
    if faltan:
        sys.exit("A la hoja le faltan estas columnas: " + ", ".join(faltan))

    def v(fila, nombre):
        if norm(nombre) not in col:
            return ""
        valor = (fila.get(col[norm(nombre)]) or "").strip()
        if nombre == "id" and not re.fullmatch(r"[A-Za-z0-9_-]{11}", valor):
            # Sheets convierte en fórmula (#NAME?) los ID que empiezan con «-»: se toma de la url
            m = re.search(r"v=([A-Za-z0-9_-]{11})", v(fila, "url"))
            valor = m.group(1) if m else valor
        return valor

    txt = {p.stem: p for p in TRANSCRIPCIONES.glob("*.txt")}
    ids_hoja = {v(f, "id") for f in filas}
    ids_videos = set(videos)
    reportes = {}          # responsable -> [(fila, id, título YouTube, [(gravedad, mensaje)])]
    salida, n_err, n_av = [], 0, 0

    def reportar(responsable, nfila, vid, titulo_yt, mensajes):
        nonlocal n_err, n_av
        if mensajes:
            reportes.setdefault(responsable or "(sin responsable)", []).append((nfila, vid, titulo_yt, mensajes))
            n_err += sum(g == "✗" for g, _ in mensajes)
            n_av += sum(g == "⚠" for g, _ in mensajes)

    # Transcripciones cuyo nombre de archivo no corresponde a ningún video de la hoja
    for vid in sorted(set(txt) - ids_hoja):
        if vid in ids_videos:
            titulo_yt, _, consid = videos[vid]
            reportar("(transcripciones sin fila en «metadatos»)", "-", vid, titulo_yt, [("⚠",
                     f"Hay transcripción pero no hay fila en «metadatos» (en «videos», «¿Debe ser considerado?» = «{consid or 'vacío'}»): no se publica.")])
            continue
        cerca = difflib.get_close_matches(vid, ids_videos, n=1, cutoff=0.7)
        pista = f" ¿Quisiste decir {cerca[0]}?" if cerca else ""
        reportar("(archivos con ID inexistente)", "-", vid, "", [("✗",
                 f"Existe data/transcripciones/{vid}.txt pero ese ID no es un video del canal: el nombre del archivo está mal escrito.{pista}")])

    for i, fila in enumerate(filas, start=2):          # fila 1 = encabezados
        vid = v(fila, "id")
        resp = v(fila, "responsable")
        titulo_yt, dur, consid = videos.get(vid, (fila.get(col.get("titulo_youtube", ""), ""), 0, ""))
        llenas = [c for c in NUEVAS if v(fila, c)]
        m = []
        if vid not in txt:
            if llenas:
                m.append(("⚠", "Hay metadatos pero no hay transcripción de este video en el repo (¿su PR aún no se fusiona?)."))
            reportar(resp, i, vid, titulo_yt, m)
            continue
        if consid == "no":
            reportar(resp, i, vid, titulo_yt, [("⚠", "En la pestaña «videos», «¿Debe ser considerado?» dice No: no se publica. Si es un error, cámbiala a Sí.")])
            continue

        t = leer_transcripcion(txt[vid])
        vacias = [c for c in OBLIGATORIAS if not v(fila, c)]
        if vacias:
            m.append(("✗", "Faltan datos: " + ", ".join(vacias) + "."))

        titulo = v(fila, "titulo")
        tipo = v(fila, "tipo")
        tipo = SINONIMOS_TIPO.get(norm(tipo), tipo)
        if tipo and norm(tipo) not in [norm(x) for x in TIPOS]:
            cerca = difflib.get_close_matches(norm(tipo), [norm(x) for x in TIPOS], n=1, cutoff=0.6)
            pista = f" ¿Quisiste decir «{TIPOS[[norm(x) for x in TIPOS].index(cerca[0])]}»?" if cerca else ""
            m.append(("✗", f"Tipo «{tipo}» no existe. Usa uno de: {', '.join(TIPOS)}.{pista}"))
        else:
            tipo = next((x for x in TIPOS if norm(x) == norm(tipo)), tipo)

        # Año: no confiable (ver OBLIGATORIAS). Se guarda solo si son 4 cifras plausibles; no se muestra.
        año = v(fila, "año")
        año = año if re.fullmatch(r"\d{4}", año) and AÑO_MIN <= int(año) <= date.today().year else ""

        # Serie: muchos escribieron Sí/No en vez del nombre -> se toma como vacío.
        serie = "" if norm(v(fila, "serie")) in VACIO else v(fila, "serie")
        n_ses = re.match(r"\s*(\d{1,2})", v(fila, "sesion"))
        sesion = n_ses.group(1) if n_ses else ""

        # Idioma: si falta, se deduce del texto de la transcripción.
        idioma = IDIOMAS.get(norm(v(fila, "idioma")))
        if v(fila, "idioma") and not idioma:
            m.append(("✗", f"Idioma «{v(fila, 'idioma')}» no válido: escribe es o en."))
        elif not idioma and t["idioma"]:
            idioma = t["idioma"]
            vacias = [c for c in vacias if c != "idioma"]
            m = [x for x in m if not x[1].startswith("Faltan datos")] + ([("✗", "Faltan datos: " + ", ".join(vacias) + ".")] if vacias else [])
        elif idioma and t["idioma"] and idioma != t["idioma"]:
            m.append(("⚠", f"Idioma «{idioma}», pero la transcripción parece estar en «{t['idioma']}»."))

        invitados, moderadores = personas(v(fila, "invitados")), personas(v(fila, "moderadores"))
        # Quien está en las dos columnas es moderador: no se muestra como participante.
        ambos = [n for n in invitados if norm(n) in {norm(x) for x in moderadores}]
        if ambos:
            invitados = [n for n in invitados if n not in ambos]
            m.append(("ℹ", f"{', '.join(ambos)} está en invitados y en moderadores: se toma como moderador y no aparece como participante."))
        if not invitados and "invitados" not in vacias:
            m.append(("✗", f"Invitados «{v(fila, 'invitados')}»: no queda ningún nombre de persona."))
        validos = {"invitados": invitados, "moderadores": moderadores}
        for n in invitados:
            if len(n.split()) < 2:
                m.append(("⚠", f"Invitado «{n}» parece un nombre incompleto (falta apellido)."))

        equivalencias = {}
        habla = {norm(h): h for h in t["hablantes"]}
        gente = {norm(p) for p in invitados + moderadores}
        for par in lista(v(fila, "equivalencias")):
            if "=" not in par:
                m.append(("✗", f"Equivalencia «{par}» mal escrita: debe ser etiqueta=Nombre Apellido."))
                continue
            etiqueta, nombre = (x.strip() for x in par.split("=", 1))
            if norm(etiqueta) not in habla:
                m.append(("✗", f"Equivalencia «{par}»: «{etiqueta}» no aparece como hablante en la transcripción."))
            if norm(nombre) not in gente:
                m.append(("✗", f"Equivalencia «{par}»: «{nombre}» debe estar también en invitados o moderadores."))
            equivalencias[habla.get(norm(etiqueta), etiqueta)] = nombre

        # ¿Corresponden los datos a esta grabación? Cada persona debe hablar en la transcripción.
        voces = {norm(h) for h in t["hablantes"]} | {norm(n) for n in equivalencias.values()}
        if not t["hablantes"]:
            m.append(("⚠", "La transcripción no marca hablantes (>> Nombre:): no se pudo comprobar que los invitados correspondan a este video."))
        else:
            for quien in ("invitados", "moderadores"):
                for n in validos[quien]:
                    if norm(n) in voces:
                        continue
                    etiqueta = empatar(n, t["hablantes"])
                    if etiqueta:                    # se empata solo: en el sitio la etiqueta se muestra como el nombre de la hoja
                        equivalencias[etiqueta] = n
                        voces.add(norm(n))
                        if quien == "invitados" and not norm(etiqueta).endswith(norm(n)):
                            m.append(("ℹ", f"En el texto dice «{etiqueta}» y en la hoja «{n}»: el sitio mostrará «{n}». Revisa que esté bien escrito."))
                    elif quien == "invitados":
                        m.append(("✗", f"«{n}» está en invitados pero no habla en la transcripción de este video "
                                       f"(hablantes: {', '.join(sorted(t['hablantes'])[:6])}). ¿Fila de otro video o etiqueta genérica?"))
            mapeadas = gente | {norm(e) for e in equivalencias}
            sueltos = []
            for h in sorted(t["hablantes"]):
                if PARTICIPANTE.match(h) or norm(h) in mapeadas:
                    continue
                if not ROL_GENERICO.match(h) and len(h.split()) >= 2:
                    sueltos.append(h)        # nombre completo que no está en la hoja: ¿panelista olvidado?
            if sueltos:
                m.append(("⚠", "Hablan en el texto con nombre completo pero no están en la hoja: " + ", ".join(sueltos) +
                               ". Si son panelistas, agrégalos a invitados; si son moderadores o público, está bien."))

        for n in invitados:
            if norm(n) in norm(titulo):
                m.append(("⚠", f"El título incluye el nombre «{n}»: el título va sin el nombre del invitado."))

        if dur and t["ultimo"] > dur + 60:
            m.append(("⚠", f"La transcripción llega a {t['ultimo'] // 60} min y el video dura {dur // 60} min: ¿es la transcripción de otro video?"))

        reportar(resp, i, vid, titulo_yt, m)
        salida.append({
            "id": vid, "titulo": titulo, "tipo": tipo, "año": int(año) if año.isdigit() else None,
            "serie": serie or None, "sesion": int(sesion) if sesion.isdigit() else None,
            "idioma": idioma, "invitados": invitados, "moderadores": moderadores,
            "equivalencias": equivalencias, "resumen": v(fila, "resumen") or None,
            "titulo_youtube": titulo_yt, "duracion_s": dur,
        })

    # Reporte agrupado por responsable
    for resp in sorted(reportes, key=norm):
        print(f"\n■ {resp}")
        for nfila, vid, titulo_yt, mensajes in reportes[resp]:
            print(f"  fila {nfila} · {vid} · {titulo_yt[:70]}")
            for g, msg in mensajes:
                print(f"     {g} {msg}")

    print(f"\nRevisadas {len(salida)} grabaciones con transcripción · {n_err} errores (✗) · {n_av} avisos (⚠)")
    if n_err and borrador:
        print("⚠ BORRADOR: se escribe metadatos.json CON errores, solo para probar en local. NO publicar así.")
    elif n_err:
        print("No se escribió metadatos.json: corrige los errores en la hoja, descárgala otra vez y vuelve a correr el script.")
        sys.exit(1)
    salida.sort(key=lambda x: x["id"])
    if n_err and borrador:                   # marca que la compilación en GitHub rechaza
        for x in salida: x["borrador"] = True
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Escrito {SALIDA.relative_to(RAIZ)} ({len(salida)} grabaciones).")


if __name__ == "__main__":
    main()
