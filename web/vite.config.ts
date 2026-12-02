import { defineConfig } from 'vitest/config';

// base relativ, damit die gebaute Seite auch unter einem Unterpfad laeuft
// (zum Beispiel spaeter GitHub Pages). Bereitgestellt wird hier nichts.
export default defineConfig({
  base: './',
  build: { target: 'es2022' },
  server: {
    // Die Tests lesen die Testvektoren aus ../protocol direkt von der Platte.
    fs: { allow: ['..'] },
  },
  test: {
    include: ['test/**/*.test.ts'],
    environment: 'node',
  },
});
