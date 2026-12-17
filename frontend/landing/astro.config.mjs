// @ts-check
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://tiagosr.pt',
  trailingSlash: 'ignore',
  build: {
    // A strict CSP (no 'unsafe-inline') needs every stylesheet as a file.
    inlineStylesheets: 'never',
    format: 'directory',
  },
  integrations: [sitemap()],
  vite: {
    plugins: [tailwindcss()],
    build: { assetsInlineLimit: 0 },
  },
});
