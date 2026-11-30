"""Verificación final de las transcripciones con las reglas del SITIO (no las de los estudiantes).
Uso: verificar_final.py [carpeta] [duraciones]   -> sale con 1 si hay errores.
  carpeta:     por omisión data/transcripciones
  duraciones:  data/metadatos.json (por omisión) o el CSV de la pestaña «videos» de la hoja."""
import re, sys, glob, os, csv, json
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
carpeta = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, 'data', 'transcripciones')
videos = sys.argv[2] if len(sys.argv) > 2 else os.path.join(RAIZ, 'data', 'metadatos.json')
dur = {}
if videos.endswith('.json'):
    if os.path.exists(videos):
        dur = {g['id']: int(g.get('duracion_s') or 0) for g in json.load(open(videos, encoding='utf-8')) if g.get('duracion_s')}
else:
    for r in csv.DictReader(open(videos, encoding='utf-8-sig')):
        m = re.search(r'v=([A-Za-z0-9_-]{11})', r.get('url') or '')
        d = (r.get('duration') or '').strip()
        if m and re.fullmatch(r'\d+(\.\d+)?', d): dur[m.group(1)] = int(float(d))
T = r'\[(\d+):(\d{2})(?::(\d{2}))?\]'
LINEA = re.compile(r'^' + T + r'\s*(.*)$')            # igual que el parser del sitio
HABLANTE = re.compile(r'^>>>?\s*([^:>]{1,40}?)\s*:\s*(.*)$')
GENERICAS = re.compile(r'^(Participante( \d+)?|Participantes|Moderador|Moderadora|Moderador/a|Presentador|Presentadora|Presentador/a( \d+)?|Conferencista|Mediador)$')
seg = lambda m: (int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])) if m[3] else int(m[1]) * 60 + int(m[2])
errores = 0
for p in sorted(glob.glob(os.path.join(carpeta, '*.txt'))):
    i = os.path.basename(p)[:-4]; e = []
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', i): e.append('nombre de archivo no es un ID de YouTube')
    texto = open(p, encoding='utf-8-sig').read()
    previo, primera, ultimo = -1, True, 0
    for n, l in enumerate(texto.split('\n'), 1):
        l = l.strip()
        if not l: continue
        m = LINEA.match(l)
        if not m: e.append(f'l.{n}: línea sin tiempo (el sitio la descartaría)'); continue
        s = seg(m); resto = m[4]
        if s < previo: e.append(f'l.{n}: el tiempo retrocede')
        previo = s; ultimo = max(ultimo, s)
        if re.search(T, resto): e.append(f'l.{n}: tiempo dentro de la línea')
        if resto.startswith('>'):
            h = HABLANTE.match(resto)
            if not h: e.append(f'l.{n}: marca de hablante mal formada o nombre de más de 40 caracteres')
            else:
                nom = h[1].strip()
                if '?' in nom or '(' in nom or 'desconocid' in nom.lower(): e.append(f'l.{n}: hablante dudoso «{nom}»')
                elif not GENERICAS.match(nom) and not re.fullmatch(r"[A-ZÁÉÍÓÚÑÜ][\w.'’-]*(?: (?:[A-ZÁÉÍÓÚÑÜ][\w.'’-]*|de|del|la|las|los|y|e|van|von|da|di))*", nom):
                    e.append(f'l.{n}: etiqueta de hablante rara «{nom}»')
        elif primera: e.append(f'l.{n}: la primera línea no indica hablante')
        if '[?]' in resto: e.append(f'l.{n}: marca [?] sin resolver')
        if re.search(r'\[cite|\*\*|^#|^(>>[^:]*:\s*)?(aquí tienes|here is the)', resto, re.I): e.append(f'l.{n}: restos de IA o Markdown')
        primera = False
    if i in dur and ultimo > dur[i] + 60: e.append(f'el último tiempo ({ultimo//60} min) pasa la duración del video ({dur[i]//60} min)')
    if e:
        errores += len(e)
        resumen = {}
        for x in e: resumen.setdefault(re.sub(r'^l\.\d+: ', '', x), []).append(x.split(':')[0])
        print(i); [print(f'   {k}  ({", ".join(v[:5])}{"…" if len(v) > 5 else ""})') for k, v in resumen.items()]
print(f'\n{len(glob.glob(os.path.join(carpeta, "*.txt")))} archivos · {errores} errores')
sys.exit(1 if errores else 0)
