import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [svelte()],
  clearScreen: false,
  // TAURI_DEV_HOST: la IP del PC cuando se prueba en un móvil conectado
  server: { port: 1430, strictPort: true, host: process.env.TAURI_DEV_HOST || false, watch: { ignored: ['**/src-tauri/**'] } },
  build: { target: 'es2022' },
});
