// @ts-check
import { defineConfig } from 'astro/config';

// https://astro.build/config
export default defineConfig({
  // Dirección donde se publicará en GitHub Pages: https://laboratorio-de-hd.github.io/CAR/
  site: 'https://laboratorio-de-hd.github.io',
  // En GitHub Actions el workflow pasa el nombre del repositorio (CAR, o CAR-ensayo en las pruebas).
  base: process.env.SITIO_BASE || '/CAR',
  // Todas las direcciones terminan en "/" (ej. /CAR/archivo/), igual que en GitHub Pages.
  trailingSlash: 'always',
});
