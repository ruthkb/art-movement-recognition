import { defineConfig } from 'vite';

// Relative paths, so the build works from GitHub Pages or any folder of another site.
export default defineConfig({
  root: import.meta.dirname,
  base: './',
  build: {
    target: 'es2022',
    chunkSizeWarningLimit: 700, // three.js
  },
});
