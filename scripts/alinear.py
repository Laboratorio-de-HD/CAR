"""Da tiempos finos a transcripciones con líneas enormes, alineando con los subtítulos de YouTube.
Parte cada línea de más de MAX palabras en oraciones; cada oración recibe el tiempo en que los subtítulos
registran sus palabras. El texto NO cambia (se verifica). Los tiempos nunca retroceden ni son anteriores
al tiempo original de la línea.
Uso: alinear.py transcripcion.txt subtitulos.vtt [--escribir]"""
import re, sys, difflib, unicodedata
MAX = 120
def norm(w):
    w = unicodedata.normalize('NFD', w.lower()); w = ''.join(c for c in w if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-zñ0-9]', '', w)
def cues(p):
    out, t = [], None
    for l in open(p, encoding='utf-8'):
        m = re.match(r'(\d+):(\d+):(\d+)\.\d+ -->', l)
        if m: t = int(m[1])*3600 + int(m[2])*60 + int(m[3]); continue
        l = re.sub(r'<[^>]*>', '', l).strip()
        if t is not None and l and '-->' not in l and l not in ('WEBVTT',): out.append((t, l))
    vistos, res = set(), []
    for t, l in out:
        if l not in vistos: vistos.add(l); res.append((t, l))
    return res
def fmt(s):
    h, m, x = s // 3600, (s % 3600) // 60, s % 60
    return f'[{h}:{m:02d}:{x:02d}]' if h else f'[{m:02d}:{x:02d}]'
def seg(m): return int(m[1])*3600+int(m[2])*60+int(m[3]) if m[3] else int(m[1])*60+int(m[2])
def alinear(txt_path, vtt_path, retiempo=False):
    sub = [(t, norm(w)) for t, l in cues(vtt_path) for w in l.split() if norm(w)]
    lineas = [l.strip() for l in open(txt_path, encoding='utf-8-sig') if l.strip()]
    # palabras del texto con referencia (línea, posición)
    piezas = []   # por línea: (tiempo, prefijo_hablante, [oraciones])
    tw = []       # palabras normalizadas del texto completo
    for l in lineas:
        m = re.match(r'\[(\d+):(\d{2})(?::(\d{2}))?\]\s*(>>[^:\n]{1,60}:\s*)?(.*)', l)
        t0, pref, cuerpo = seg(m), (m[4] or ''), m[5]
        oraciones = [cuerpo] if len(cuerpo.split()) <= MAX else [o for o in re.split(r'(?<=[.?!…»”])\s+(?=[¿¡«“"A-ZÁÉÍÓÚÑ])', cuerpo) if o]
        ini = []
        for o in oraciones:
            ini.append(len(tw)); tw += [norm(w) for w in o.split() if norm(w)]
        piezas.append((t0, pref, oraciones, ini))
    sm = difflib.SequenceMatcher(None, tw, [w for _, w in sub], autojunk=False)
    mapa = {}
    for a, b, n in sm.get_matching_blocks():
        if n >= 3:
            for k in range(n): mapa[a + k] = sub[b + k][0]
    claves = sorted(mapa)
    import bisect
    def tiempo(k):   # tiempo de la primera palabra emparejada en o después de k (o la anterior)
        j = bisect.bisect_left(claves, k)
        if j < len(claves) and claves[j] - k < 40: return mapa[claves[j]]
        return mapa[claves[j-1]] if j else None
    salida, previo, emparejadas = [], 0, len(mapa)
    for t0, pref, oraciones, ini in piezas:
        for n, (o, k) in enumerate(zip(oraciones, ini)):
            if retiempo:        # los tiempos originales están mal: todos salen de los subtítulos
                t = max(tiempo(k) or previo, previo)
            else:
                t = t0 if n == 0 else (tiempo(k) or previo)
                t = max(t, previo, t0)
            salida.append(f'{fmt(t)} {pref if n == 0 else ""}{o}'.rstrip())
            previo = t
    return salida, emparejadas / max(1, len(tw))
if __name__ == '__main__':
    p, v = sys.argv[1], sys.argv[2]
    salida, frac = alinear(p, v, retiempo='--retiempo' in sys.argv)
    antes = [w for l in open(p, encoding='utf-8-sig') for w in re.sub(r'^\s*\[[\d:]+\]', '', l).split()]
    despues = [w for l in salida for w in re.sub(r'^\[[\d:]+\]', '', l).split()]
    assert antes == despues, 'cambió el texto'
    print(f'{p.split("/")[-1]}: {len(salida)} líneas (antes {sum(1 for l in open(p) if l.strip())}); palabras alineadas {frac:.0%}; texto idéntico')
    if '--escribir' in sys.argv: open(p, 'w', encoding='utf-8').write('\n'.join(salida) + '\n')
    else: print('\n'.join(salida[:6]))
