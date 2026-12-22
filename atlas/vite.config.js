import { resolve } from 'node:path';
import { defineConfig } from 'vite';

// Relative paths, so the build works from GitHub Pages or any folder of another site.
export default defineConfig({
  root: import.meta.dirname,
  base: './',
  build: {
    target: 'es2022',
    chunkSizeWarningLimit: 700, // three.js
    rollupOptions: {
      input: {
        index: resolve(import.meta.dirname, 'index.html'),
        cabine: resolve(import.meta.dirname, 'cabine.html'),
        pranchas: resolve(import.meta.dirname, 'pranchas.html'),
      },
    },
  },
});
