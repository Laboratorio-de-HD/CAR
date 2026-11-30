// Lee las transcripciones y los metadatos al compilar el sitio.
// Las rutas son relativas a la carpeta web/: los datos están en ../data/
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';

const DATOS = path.resolve(process.cwd(), '../data');
const TRANSCRIPCIONES = path.join(DATOS, 'transcripciones');

export interface Fragmento { inicio: number; texto: string }
export interface Turno { hablante: string; fragmentos: Fragmento[] }
export interface Grabacion {
  id: string;
  titulo: string;            // título limpio (de la hoja de metadatos), sin el nombre del invitado
  tipo: string;              // conferencia, seminario, conversación…
  serie: string | null;
  sesion: number | null;
  duracion: number;          // segundos
  idioma: string;            // idioma de la grabación (es, en)
  invitados: string[];       // participantes que se muestran (de la hoja); NUNCA moderadores ni público
  turnos: Turno[];
  hablantes: string[];       // etiquetas que hablan en el texto, de más a menos texto
}

// Lo que escribe scripts/metadatos.py (solo con 0 errores)
interface Metadato {
  id: string; titulo: string; tipo: string; serie: string | null; sesion: number | null; idioma: string;
  invitados: string[]; moderadores: string[]; equivalencias: Record<string, string>; duracion_s: number;
}

const TIEMPO = /^\[(\d+):(\d{2})(?::(\d{2}))?\]\s*(.*)$/;
const HABLANTE = /^>>>?\s*([^:>]{1,40}?)\s*:\s*(.*)$/;   // tolera ">>>" (error frecuente)

// Etiquetas que no son personas identificadas: no van al índice de participantes.
const ANONIMO = /^(participante(\s+\d+)?|participant(\s+\d+)?|público|audience|moderador\/a|moderador|moderadora|moderator|host|presentador\/a|presentador|presentadora|presenter|conferencista|ponente|speaker|interviewer|hablante)\b|desconocid|unknown/i;
export const esPersona = (nombre: string) => !ANONIMO.test(nombre.trim());

export function leerTranscripcion(texto: string): Turno[] {
  const turnos: Turno[] = [];
  let actual: Turno | null = null;
  for (const linea of texto.replace(/^﻿/, '').split(/\r?\n/)) {
    const m = linea.trim().match(TIEMPO);
    if (!m) continue;                                  // ignora líneas en blanco
    const inicio = m[3] !== undefined ? +m[1] * 3600 + +m[2] * 60 + +m[3] : +m[1] * 60 + +m[2];
    let texto = m[4];
    const h = texto.match(HABLANTE);
    if (h) { actual = { hablante: h[1].trim(), fragmentos: [] }; turnos.push(actual); texto = h[2]; }
    else if (!actual) { actual = { hablante: '', fragmentos: [] }; turnos.push(actual); }
    if (texto) actual.fragmentos.push({ inicio, texto });
  }
  return turnos;
}

// La compilación FALLA si no hay metadatos o si una transcripción no tiene fila en la hoja.
function leerMetadatos(): Map<string, Metadato> {
  const archivo = path.join(DATOS, 'metadatos.json');
  if (!fs.existsSync(archivo))
    throw new Error('Falta data/metadatos.json. Genéralo con: python3 scripts/metadatos.py --descargar');
  const lista: (Metadato & { borrador?: boolean })[] = JSON.parse(fs.readFileSync(archivo, 'utf-8'));
  if (lista.some((m) => m.borrador)) {
    // metadatos.py --borrador solo sirve para probar en local: en GitHub (CI=true) no se publica.
    if (process.env.CI) throw new Error('data/metadatos.json es un BORRADOR (tiene errores en la hoja): no se publica.');
    console.warn('⚠ data/metadatos.json es un BORRADOR: solo para pruebas locales.');
  }
  return new Map(lista.map((m) => [m.id, m]));
}

// Registro de verificación (scripts/verificar_subtitulos.py): cada transcripción publicada debe
// haberse comparado con los subtítulos de su video, y no haber cambiado desde entonces.
function revisarRegistro(archivos: string[]) {
  const archivo = path.join(DATOS, 'verificacion.json');
  const registro: Record<string, { sha256: string }> = fs.existsSync(archivo) ? JSON.parse(fs.readFileSync(archivo, 'utf-8')) : {};
  const malos = archivos.filter((f) => {
    const huella = crypto.createHash('sha256').update(fs.readFileSync(path.join(TRANSCRIPCIONES, f))).digest('hex');
    return registro[f.slice(0, 11)]?.sha256 !== huella;
  });
  if (malos.length)
    throw new Error(`Transcripciones sin verificar o modificadas desde su verificación: ${malos.map((f) => f.slice(0, 11)).join(', ')}.
Verifícalas con: python3 scripts/verificar_subtitulos.py ID`);
}

let cache: Grabacion[] | null = null;

export function grabaciones(): Grabacion[] {
  if (cache) return cache;
  const meta = leerMetadatos();
  const archivos = fs.readdirSync(TRANSCRIPCIONES).filter((f) => /^[A-Za-z0-9_-]{11}\.txt$/.test(f));
  revisarRegistro(archivos);
  const sinFila = archivos.map((f) => f.slice(0, 11)).filter((id) => !meta.has(id));
  if (sinFila.length)
    throw new Error(`Transcripciones sin fila en metadatos.json (no se pueden publicar): ${sinFila.join(', ')}`);
  cache = archivos.map((f) => {
    const id = f.slice(0, 11);
    const m = meta.get(id)!;
    const turnos = leerTranscripcion(fs.readFileSync(path.join(TRANSCRIPCIONES, f), 'utf-8'));
    // Equivalencias de la hoja: la etiqueta del texto («Agustín») se muestra con el nombre de la hoja.
    for (const t of turnos) t.hablante = m.equivalencias?.[t.hablante] ?? t.hablante;
    const faltan = ['titulo', 'tipo', 'idioma'].filter((c) => !(m as any)[c]);
    if (faltan.length || !m.invitados?.length)
      throw new Error(`${id}: faltan datos en metadatos.json (${[...faltan, ...(m.invitados?.length ? [] : ['invitados'])].join(', ')})`);
    // Hablantes ordenados por cuánto hablan: primero el invitado principal, no el moderador.
    const volumen = new Map<string, number>();
    for (const t of turnos) if (t.hablante)
      volumen.set(t.hablante, (volumen.get(t.hablante) ?? 0) + t.fragmentos.reduce((s, f) => s + f.texto.length, 0));
    const hablantes = [...volumen].sort((a, b) => b[1] - a[1]).map(([n]) => n);
    const ultimo = turnos.at(-1)?.fragmentos.at(-1)?.inicio ?? 0;
    return { id, titulo: m.titulo, tipo: m.tipo, serie: m.serie, sesion: m.sesion, duracion: m.duracion_s || ultimo,
             idioma: m.idioma, invitados: m.invitados, turnos, hablantes };
  });
  return cache;
}

// Dirección de cada persona: "François Vallaeys" → "francois-vallaeys"
export const slug = (t: string) =>
  t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

// Clave para ordenar por apellido: por ahora, la última palabra del nombre.
// PROVISIONAL: con dos apellidos ("Gabriel García Márquez") ordena por el segundo; los metadatos podrán corregirlo.
export const claveApellido = (nombre: string) => {
  const partes = nombre.trim().split(/\s+/);
  return `${partes.at(-1)} ${partes.slice(0, -1).join(' ')}`.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
};

export interface Aparicion { id: string; titulo: string; tipo: string; desde: number }
export interface Persona { nombre: string; slug: string; apariciones: Aparicion[] }

// Participantes = SOLO los invitados de la hoja de metadatos (decisión 2026-11-28):
// ni moderadores ni público, aunque hablen en la transcripción.
export function personas(): Persona[] {
  const mapa = new Map<string, Persona>();
  for (const g of grabaciones()) {
    for (const nombre of g.invitados) {
      const clave = slug(nombre);
      const p = mapa.get(clave) ?? { nombre, slug: clave, apariciones: [] };
      const desde = g.turnos.find((t) => t.hablante === nombre)?.fragmentos[0]?.inicio ?? 0;
      p.apariciones.push({ id: g.id, titulo: g.titulo, tipo: g.tipo, desde });
      mapa.set(clave, p);
    }
  }
  return [...mapa.values()].sort((a, b) => claveApellido(a.nombre).localeCompare(claveApellido(b.nombre), 'es'));
}

// Participantes con nombre, con el número de grabaciones en que aparecen (para el Inicio).
export function participantes(): { nombre: string; slug: string; grabaciones: number }[] {
  return personas().map((p) => ({ nombre: p.nombre, slug: p.slug, grabaciones: p.apariciones.length }))
    .sort((a, b) => b.grabaciones - a.grabaciones || a.nombre.localeCompare(b.nombre, 'es'));
}

// Tipo con mayúscula inicial para mostrar: "presentación de libro" → "Presentación de libro".
export const tipoVisible = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

// Agrupa los fragmentos de cada turno en párrafos de lectura.
// Se cierra un párrafo al llegar a ~550 caracteres o al cambiar de hablante.
export interface Parrafo { inicio: number; fragmentos: Fragmento[] }
export interface Bloque { hablante: string; mostrarNombre: boolean; parrafos: Parrafo[] }
const LARGO_PARRAFO = 550;

export function bloques(turnos: Turno[]): Bloque[] {
  const salida: Bloque[] = [];
  let anterior: string | null = null;
  let actual: Parrafo | null = null, largo = 0;
  for (const t of turnos) {
    if (!t.fragmentos.length) continue;
    // Si la misma persona sigue hablando (">> Nombre:" repetido), continúa su bloque y su párrafo.
    const sigue = salida.length > 0 && t.hablante === anterior;
    if (!sigue) {
      salida.push({ hablante: t.hablante, mostrarNombre: !!t.hablante, parrafos: [] });
      actual = null;
    }
    const bloque = salida[salida.length - 1];
    for (const f of t.fragmentos) {
      if (!actual || largo >= LARGO_PARRAFO) { actual = { inicio: f.inicio, fragmentos: [] }; bloque.parrafos.push(actual); largo = 0; }
      actual.fragmentos.push(f); largo += f.texto.length + 1;
    }
    anterior = t.hablante;
  }
  return salida;
}

export const minutos = (s: number) => `${Math.round(s / 60)} min`;
export const reloj = (s: number) => {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}` : `${m}:${String(x).padStart(2, '0')}`;
};
