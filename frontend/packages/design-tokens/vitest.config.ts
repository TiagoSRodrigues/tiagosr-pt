import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['test/**/*.test.ts'],
    // The package's ESM imports omit file extensions; let Vite resolve them.
    server: { deps: { inline: ['@material/material-color-utilities'] } },
  },
});
