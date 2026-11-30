// Datos que usan las dos versiones del Inicio.
import { grabaciones } from './datos';

// PROVISIONAL: temas de ejemplo mientras no exista el catálogo (etiquetas con LLM → catálogo cerrado).
export const TEMAS_PROVISIONALES = [
  'ética', 'ciudadanía', 'literatura', 'filosofía', 'política', 'hermenéutica',
  'feminismo', 'ciencia', 'tecnología', 'educación', 'novela', 'cine', 'tolerancia', 'escritura', 'democracia',
];


// CITAS AUTOMÁTICAS (decisión del usuario, 2026-11-21: no se registran a mano; los videos son largos).
// Reglas para que la frase funcione sola y no saque de contexto a nadie:
// - solo de quien más habla en la grabación (el invitado), nunca del moderador o del público;
// - entre el 15 % y el 85 % de la grabación (después de la presentación, antes de las preguntas);
// - una o dos oraciones completas, de 80 a 200 caracteres, dentro de un mismo fragmento (tiempo exacto);
// - sin preguntas, sin comillas (suele ser leer a otro autor), sin arranques orales ni referencias
//   al contexto ("esto", "como les decía", "ustedes").
// Se toman hasta 5 por grabación, repartidas a lo largo del video; el Inicio elige una al azar.
const ARRANQUE = /^(muchas gracias|muchísimas gracias|gracias|bien|bueno|entonces|pues|sí|no,|y |o sea|este|esta|esto|eso|esa|ese|ahí|aquí|ahora|pero|porque|que |lo que|como les|como decía|digamos|claro|vamos|voy|él|ella|ellos|ellas|uy|ay|oye|mire|dice|debe ser)(?=[\s,.;:!?]|$)/i;   // sin \b: falla con acentos ("Sí,")
const CONTEXTO = /(\?|¿|"|«|»|“|”|\[|\.\.\.|…|ustedes|usted|les decía|como dije|decía antes|hace un momento|esta tarde|esta noche|esta mañana|aquí presentes|voy a|etcétera|bueno,|por decirlo|o sea)/i;
const REPETIDA = /(^|\s)(\p{L}+) \2(\s|,|\.)/iu;   // "Es es", "la la": titubeo que quedó en la transcripción

// Puntaje: prefiere afirmaciones generales ("La ética es…") sobre anécdotas en primera persona.
function puntaje(x: string): number {
  let p = 0;
  if (/\b(es|son|era|debe|deben|tiene|tienen|significa|consiste|depende)\b/i.test(x)) p += 2;
  if (/^(El|La|Los|Las|Un|Una|Todo|Toda|Nadie|Ninguna|Ningún|Cada)\s/.test(x)) p += 2;
  if (/\b(yo|me|mi|mí|he|hemos|nos|nuestro|nuestra)\b/i.test(x)) p -= 2;
  if (/\d/.test(x)) p -= 1;
  if (x.length >= 100 && x.length <= 170) p += 1;
  return p;
}

export interface Cita { texto: string; hablante: string; titulo: string; id: string; inicio: number }

export function citasCandidatas(porGrabacion = 5): Cita[] {
  const todas: Cita[] = [];
  for (const g of grabaciones()) {
    if (g.idioma !== 'es') continue;   // las reglas de selección solo funcionan en español
    const principal = g.invitados[0];   // la cita es siempre del primer invitado de la hoja
    if (!principal) continue;
    const desde = g.duracion * 0.15, hasta = g.duracion * 0.85;
    const candidatas: Cita[] = [];
    let anteriorTermina = true;   // ¿el fragmento anterior terminó en punto? si no, la 1.ª oración es continuación
    for (const t of g.turnos) {
      for (const f of t.fragmentos) {
        const terminaba = anteriorTermina;
        anteriorTermina = /[.!?]["»”]?\s*$/.test(f.texto);
        if (t.hablante !== principal || f.inicio < desde || f.inicio > hasta) continue;
        const oraciones = f.texto.match(/[^.!?…]+[.!?…]+/g)?.map((o) => o.trim()) ?? [];
        for (let i = terminaba ? 0 : 1; i < oraciones.length; i++) {
          for (const x of [oraciones[i], `${oraciones[i]} ${oraciones[i + 1] ?? ''}`.trim()]) {
            if (x.length < 80 || x.length > 200) continue;
            if (!/^[A-ZÁÉÍÓÚÑ]/.test(x) || !/\.$/.test(x)) continue;
            if (ARRANQUE.test(x) || CONTEXTO.test(x) || REPETIDA.test(x)) continue;
            candidatas.push({ texto: x, hablante: principal, titulo: g.titulo, id: g.id, inicio: f.inicio });
            break;
          }
        }
      }
    }
    // Repartir: una por cada tramo del video, para no tomar cinco seguidas.
    const tramo = (hasta - desde) / porGrabacion;
    for (let k = 0; k < porGrabacion; k++) {
      const enTramo = candidatas.filter((c) => c.inicio >= desde + k * tramo && c.inicio < desde + (k + 1) * tramo);
      const mejor = enTramo.sort((a, b) => puntaje(b.texto) - puntaje(a.texto))[0];
      if (mejor && puntaje(mejor.texto) >= 1) todas.push(mejor);   // sin candidata aceptable, ese tramo no aporta
    }
  }
  return todas;
}
