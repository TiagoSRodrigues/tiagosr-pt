import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

// The theme script runs before first paint, inline, so its exact bytes are what the CSP
// hash (security-headers.json, computed by scripts/headers.mjs and the CDK) allows.
const themeInit = readFileSync(
  fileURLToPath(import.meta.resolve('@tiagosr/design-tokens/theme-init.js')),
  'utf8',
);

function inlineThemeScript(): Plugin {
  return {
    name: 'inline-theme-script',
    transformIndexHtml: (html) =>
      html.replace('<!--theme-init-->', `<script>${themeInit}</script>`),
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), inlineThemeScript()],
  // The release, from the git tag in CI (TIAGOSR_VERSION, as for the resource tags).
  define: { __APP_VERSION__: JSON.stringify(process.env.TIAGOSR_VERSION || 'dev') },
  server: { port: 5173, strictPort: true },
  preview: { port: 5173, strictPort: true },
  build: { target: 'es2023', sourcemap: false },
});
