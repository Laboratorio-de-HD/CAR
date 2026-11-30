// Datos generales del sitio. Cambiar aquí lo cambia en todas las páginas.

export const SITIO = {
  // Pendiente: nombre definitivo del sitio.
  nombre: 'Archivo de la Cátedra Alfonso Reyes',
  institucion: 'Cátedra Alfonso Reyes del Tecnológico de Monterrey',
  laboratorio: 'Laboratorio de Humanidades Digitales',
  repositorio: 'https://github.com/Laboratorio-de-HD/CAR',
};

// Secciones del menú, en orden. "clave" identifica la sección activa.
// mostrar: false oculta la sección del menú (la página sigue existiendo).
export const MENU = [
  { clave: 'archivo', texto: 'Archivo', ruta: 'archivo/', mostrar: true },
  { clave: 'participantes', texto: 'Participantes', ruta: 'participantes/', mostrar: true },
  // Ocultar (mostrar: false) si se publica antes de tener el catálogo de temas.
  { clave: 'temas', texto: 'Temas', ruta: 'temas/', mostrar: true },
  { clave: 'presentacion', texto: 'Presentación', ruta: 'presentacion/', mostrar: true },
  { clave: 'creditos', texto: 'Créditos', ruta: 'creditos/', mostrar: true },
];

// Convierte una ruta interna ("archivo/") en dirección completa con la base del sitio ("/CAR/archivo/").
export function enlace(ruta = ''): string {
  const base = import.meta.env.BASE_URL.replace(/\/$/, '');
  return `${base}/${ruta.replace(/^\//, '')}`;
}
