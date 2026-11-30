"""Agrega '>> ' a líneas '[t] Nombre: texto' cuyo Nombre es un hablante reconocible.
Uso: marcar.py hoja.csv carpeta_txt [--escribir]"""
import csv, re, sys, unicodedata, collections, glob, os
hoja, carpeta = sys.argv[1], sys.argv[2]; escribir = '--escribir' in sys.argv
def norm(s): return re.sub(r'\s+', ' ', re.sub(r'[^a-z ]', ' ', unicodedata.normalize('NFD', s.lower()).encode('ascii','ignore').decode())).strip()
filas = {}
for x in csv.DictReader(open(hoja)):
    m = re.search(r'v=([A-Za-z0-9_-]{11})', x['url']); i = m.group(1) if m else x['id']
    filas[i] = [n for c in ('invitados','moderadores') for n in re.split(r';|,|\s+y\s+|\s+e\s+', x[c]) if len(norm(n)) > 3]
ANON = re.compile(r'^(moderador|moderadora|presentador|presentadora|mediador|mediadora|ponente|conferencista|publico|asistente|estudiante|integrante de la audiencia|participante|pregunta|audiencia|entrevistador|entrevistadora)\b')
LIN = re.compile(r'^(﻿?\[[\d:]+\]\s+)(?!>>)([^:\n\[\]>,]{2,70}?):\s', re.M)
PARTICULA = {'de','del','la','las','los','y','e','van','von','da','di'}
total = collections.Counter()
for p in sorted(glob.glob(os.path.join(carpeta, '*.txt'))):
    i = os.path.basename(p)[:-4]; t = open(p, encoding='utf-8').read()
    conocidos = {norm(n) for n in filas.get(i, [])} | {norm(h) for h in re.findall(r'>>+\s*([^:\n]{1,60}):', t)}
    conocidos.discard('')
    cuenta = collections.Counter(norm(m.group(2)) for m in LIN.finditer(t))
    def ok(lab):
        n = norm(lab)
        palabras = lab.replace('(', ' ').replace(')', ' ').replace('/', ' ').split()
        if not n or len(palabras) > 6: return False
        if ANON.match(n) and lab[0].isupper(): return True
        if not all(w[0].isupper() or w[0].isdigit() or w.lower() in PARTICULA for w in palabras): return False
        if ANON.match(n): return True
        if any(n == k or (len(k.split()) >= 2 and (n.endswith(k) or (n in k and len(n.split()) >= 2))) for k in conocidos): return True
        return 2 <= len(palabras) <= 5 and cuenta[n] >= 5
    aceptados, rechazados = collections.Counter(), collections.Counter()
    def sub(m):
        lab = m.group(2)
        if ok(lab): aceptados[lab.strip()] += 1; return f'{m.group(1)}>> {lab.strip()}: '
        rechazados[lab.strip()] += 1; return m.group(0)
    nuevo = LIN.sub(sub, t)
    # ">> Nombre texto" sin dos puntos, cuando empieza con un nombre conocido
    def dos_puntos(m):
        for k in filas.get(i, []):
            k = k.strip()
            if k and m.group(2).startswith(k + ' ') and not m.group(2).startswith(k + ':'):
                aceptados[f'(dos puntos) {k}'] += 1; return f'{m.group(1)}>> {k}: {m.group(2)[len(k)+1:]}'
        return m.group(0)
    nuevo = re.sub(r'^(\[[\d:]+\]\s+)>>\s*([^:\n]{0,200})$', dos_puntos, nuevo, flags=re.M)
    if aceptados:
        total[i] = sum(aceptados.values())
        print(f'{i}: +{sum(aceptados.values())} ->', dict(aceptados.most_common(8)))
        dud = {k: v for k, v in rechazados.items() if v >= 2}
        if dud: print('     no tocados (≥2):', dud)
        if escribir: open(p, 'w', encoding='utf-8').write(nuevo)
print(f'\n{len(total)} archivos, {sum(total.values())} líneas', '(ESCRITO)' if escribir else '(ensayo, nada escrito)')
