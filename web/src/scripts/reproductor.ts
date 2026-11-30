// Reproductor de la página de cada grabación.
// - El reproductor de YouTube se prepara en la primera interacción con la página (mover el ratón, desplazarse, tocar).
// - Clic en una frase: salta a ese momento (2 s antes) y reproduce.
// - Si el video ya se reprodujo y el usuario baja a leer, pasa a mini-reproductor.
// - Espacio: pausa/reanuda. Esc: pausa y cierra el mini-reproductor.
// - #t=N en la dirección: lleva al párrafo de ese momento y lo resalta, sin arrancar el video.
// - Si YouTube falla, las frases abren el video en YouTube en el minuto correcto.

declare global {
  interface Window { YT: any; onYouTubeIframeAPIReady?: () => void }
}

const MARGEN = 2; // segundos que se retrocede al saltar

export function iniciarReproductor() {
  const articulo = document.querySelector<HTMLElement>('.grabacion');
  const id = articulo?.dataset.id;
  if (!articulo || !id) return;

  const caja = document.getElementById('video')!;
  const reproductor = document.getElementById('reproductor')!;
  const portadilla = document.getElementById('portadilla');
  const aviso = document.getElementById('aviso')!;
  const frases = [...document.querySelectorAll<HTMLElement>('.frase')];
  const parrafos = [...document.querySelectorAll<HTMLElement>('.parrafo')];

  let player: any = null;
  let listo = false;
  let fallo = false;
  let iniciado = false;   // ya se reprodujo alguna vez
  let visible = true;     // el lugar del video está en pantalla
  let cerrado = false;    // el usuario cerró el mini-reproductor
  let pendiente: number | null = null;

  const youtube = (s: number) => `https://www.youtube.com/watch?v=${id}&t=${Math.floor(Math.max(0, s))}s`;

  function avisar(html: string) { aviso.innerHTML = html; aviso.hidden = false; }

  function cargarAPI(): Promise<void> {
    if (window.YT?.Player) return Promise.resolve();
    return new Promise((ok, mal) => {
      const anterior = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => { anterior?.(); ok(); };
      const s = document.createElement('script');
      s.src = 'https://www.youtube.com/iframe_api';
      s.onerror = () => mal(new Error('sin conexión con YouTube'));
      document.head.appendChild(s);
      setTimeout(() => mal(new Error('YouTube tardó demasiado')), 10000);
    });
  }

  // Prepara el reproductor (sin reproducir). Se llama en la primera interacción con la página,
  // para que al hacer clic en una frase ya esté listo y el salto ocurra dentro del clic
  // (los navegadores bloquean reproducir si el clic "ya pasó" mientras cargaba YouTube).
  function preparar() {
    if (player || fallo) return;
    player = {}; // marca: ya se está preparando
    cargarAPI().then(() => {
      portadilla?.remove();
      player = new window.YT.Player('yt', {
        // Dominio sin cookies (probado en Chrome y Safari, 2026-11-21).
        host: 'https://www.youtube-nocookie.com',
        videoId: id,
        playerVars: { rel: 0, playsinline: 1, origin: location.origin },
        events: {
          onReady: () => {
            listo = true;
            if (pendiente !== null) {               // hubo un clic antes de que estuviera listo
              player.seekTo(pendiente, true); player.playVideo(); pendiente = null;
              // si el navegador bloqueó la reproducción, avisar
              setTimeout(() => { if (listo && player.getPlayerState() !== 1 && player.getPlayerState() !== 3)
                avisar('El video quedó listo en ese momento: pulsa ▶ en el reproductor.'); }, 1500);
            }
          },
          onStateChange: (e: any) => {
            if ([1, 2, 3].includes(e.data)) { iniciado = true; aviso.hidden = true; actualizarMini(); }
          },
          onError: (e: any) => {
            fallo = true; listo = false;
            avisar(`El reproductor reportó el error ${e.data}${[101, 150, 153].includes(e.data) ? ' (el video no permite insertarse)' : ''}. ` +
              `Las frases abrirán el video en YouTube en el minuto correcto.`);
          },
        },
      });
    }).catch((err) => {
      fallo = true; player = null;
      avisar(`No se pudo cargar el reproductor (${err.message}). Las frases abrirán el video en YouTube en el minuto correcto.`);
    });
  }

  function saltar(t: number) {
    const destino = Math.max(0, t - MARGEN);
    cerrado = false;
    if (fallo) { window.open(youtube(destino), '_blank', 'noopener'); return; }
    if (listo) {
      player.seekTo(destino, true); player.playVideo();   // dentro del clic: no lo bloquea el navegador
    }
    else { pendiente = destino; preparar(); }
  }

  function alternar() {
    if (!listo) { saltar(MARGEN); return; }
    if (player.getPlayerState() === 1) player.pauseVideo();
    else { cerrado = false; player.playVideo(); }
  }

  function cerrarMini() {
    if (listo) player.pauseVideo();
    cerrado = true; actualizarMini();
  }

  function actualizarMini() {
    reproductor.classList.toggle('mini', iniciado && !visible && !cerrado);
  }

  // Resalta la frase que está sonando
  function resaltar() {
    if (!listo || !player.getCurrentTime) return;
    const t = player.getCurrentTime();
    let a: HTMLElement | null = null;
    let lo = 0, hi = frases.length - 1;
    while (lo <= hi) {                       // búsqueda binaria: frases en orden de tiempo
      const mid = (lo + hi) >> 1;
      if (+frases[mid].dataset.inicio! <= t + 1) { a = frases[mid]; lo = mid + 1; } else hi = mid - 1;
    }
    document.querySelector('.frase.activa')?.classList.remove('activa');
    a?.classList.add('activa');
  }

  // #t=N → párrafo de ese momento
  function irAlHash() {
    const m = location.hash.match(/^#t=(\d+)$/);
    if (!m) return;
    const t = +m[1];
    let p: HTMLElement | null = null;
    for (const x of parrafos) { if (+x.dataset.inicio! <= t) p = x; else break; }
    if (!p) return;
    document.querySelectorAll('.parrafo.marcado').forEach((x) => x.classList.remove('marcado'));
    p.classList.add('marcado');
    p.scrollIntoView({ block: 'start' });
  }

  // ---------- Eventos ----------
  portadilla?.addEventListener('click', () => saltar(MARGEN));
  document.getElementById('cerrar')?.addEventListener('click', cerrarMini);

  document.getElementById('transcripcion')?.addEventListener('click', (e) => {
    const el = e.target as HTMLElement;
    if (el.closest('.tiempo')) return;       // el tiempo del margen es un enlace normal
    const frase = el.closest<HTMLElement>('.frase');
    if (frase && !window.getSelection()?.toString()) saltar(+frase.dataset.inicio!);
  });

  document.addEventListener('keydown', (e) => {
    const t = e.target as HTMLElement;
    const tag = t.tagName?.toLowerCase();
    if (['input', 'textarea', 'select', 'button'].includes(tag) || t.isContentEditable) return;
    if (e.key === ' ' && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); alternar(); }
    else if (e.key === 'Escape') cerrarMini();
  });

  new IntersectionObserver(([en]) => { visible = en.isIntersecting; actualizarMini(); }, { threshold: 0.25 }).observe(caja);

  for (const ev of ['pointerdown', 'pointermove', 'keydown', 'scroll', 'touchstart', 'focusin'])
    window.addEventListener(ev, preparar, { once: true, passive: true });

  window.addEventListener('hashchange', irAlHash);
  irAlHash();
  setInterval(resaltar, 500);
}
