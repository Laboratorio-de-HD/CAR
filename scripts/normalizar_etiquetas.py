"""Normaliza etiquetas de hablante (solo la etiqueta, nunca el texto). Decisión 2026-11-29.
Uso: normalizar_etiquetas.py carpeta [--escribir]"""
import re, sys, glob, os, collections
carpeta = sys.argv[1]; escribir = '--escribir' in sys.argv
FIJAS = {'Vicente (apellido desconocido)': 'Vicente Gómez Montero',
         'Gloria Bonder (cita del video)': 'Gloria Bonder',
         'Moderadora (Monterrey)': 'Moderadora',
         'Participante (nombre desconocido)': 'Participante'}
PUBLICO = re.compile(r'^(?:asistente|público|publico|estudiante|integrante de la audiencia)(?:\s*\((?:asistente|estudiante|pregunta|público)?\s*(\d+)?\))?(?:\s+(\d+))?(?:\s*\((?:público|[^)]*)\))?$|^público \((?:asistente|estudiante|pregunta) (\d+)\)$|^asistente en sala$', re.I)
def base(h):
    if h in FIJAS: return FIJAS[h]
    h2 = re.sub(r'\s*\((?:nombre desconocido)\)', '', h).strip()
    h2 = re.sub(r'^(?:Moderadora?|Dr\.?|Dra\.?)\s+(?=[A-ZÁÉÍÓÚ][a-záéíóúñ])', '', h2)
    h2 = re.sub(r'^Dr\.?\s+(?=[A-ZÁÉÍÓÚ])', '', h2)
    return h2
MARCA = re.compile(r'^(﻿?\[[\d:]+\]\s*>>\s*)([^:\n]{1,60}?)(\s*:)', re.M)
total = 0
for p in sorted(glob.glob(os.path.join(carpeta, '*.txt'))):
    t = open(p, encoding='utf-8-sig').read()
    etiquetas = list(dict.fromkeys(m.group(2).strip() for m in MARCA.finditer(t)))
    usados = {int(n) for e in etiquetas for n in re.findall(r'^Participante (\d+)$', e)}
    mapa = {}
    for e in etiquetas:
        m = PUBLICO.match(e)
        if m:
            num = next((g for g in m.groups() if g), None)
            if num and int(num) not in usados:
                mapa[e] = f'Participante {num}'; usados.add(int(num))
            else:
                k = max(usados | {0}) + 1; mapa[e] = f'Participante {k}'; usados.add(k)
        else:
            b = base(e)
            if b != e: mapa[e] = b
    if not mapa: continue
    nuevo, n = MARCA.subn(lambda m: m.group(1) + mapa.get(m.group(2).strip(), m.group(2).strip()) + m.group(3), t)
    cambios = sum(1 for m in MARCA.finditer(t) if m.group(2).strip() in mapa)
    total += cambios
    # comprobación: el texto fuera de las etiquetas no cambia
    quitar = lambda s: MARCA.sub('', s)
    assert quitar(t) == quitar(nuevo), p
    print(f'{os.path.basename(p)[:-4]}: {cambios} líneas · ' + '; '.join(f'{a} → {b}' for a, b in mapa.items()))
    if escribir: open(p, 'w', encoding='utf-8').write(nuevo)
print(f'\n{total} etiquetas', '(ESCRITO)' if escribir else '(ensayo, nada escrito)')
