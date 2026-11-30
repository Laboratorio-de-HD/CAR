"""Repara transcripciones para que el sitio no pierda texto:
1) un tiempo [mm:ss] dentro de una línea abre una línea nueva;
2) una línea sin tiempo se une a la anterior (el sitio ignora líneas sin tiempo).
Verifica que las palabras (sin tiempos) sean idénticas antes y después.
Uso: reparar_lineas.py archivo.txt [...]"""
import re, sys
T = re.compile(r'\[(?:\d+:)?\d+:\d{2}\]')
def palabras(s): return T.sub(' ', s).split()
for p in sys.argv[1:]:
    orig = open(p, encoding='utf-8-sig').read()
    salida, partidas, unidas = [], 0, 0
    for linea in orig.split('\n'):
        l = linea.strip()
        if not l:
            continue
        trozos = [x.strip() for x in re.split(r'\s*(?=\[(?:\d+:)?\d+:\d{2}\])', l) if x.strip()]
        partidas += len(trozos) - 1
        for x in trozos:
            if T.match(x):
                salida.append(x)
            elif salida:
                salida[-1] += ' ' + x; unidas += 1
            else:
                sys.exit(f'{p}: la primera línea no tiene tiempo; revisar a mano')
    nuevo = '\n'.join(salida) + '\n'
    assert palabras(orig) == palabras(nuevo), f'{p}: ¡cambiaron las palabras!'
    open(p, 'w', encoding='utf-8').write(nuevo)
    print(f'{p}: {partidas} tiempos separados, {unidas} párrafos unidos; palabras idénticas ({len(palabras(orig))})')
