// Serves dist/ the way CloudFront will: same security headers, /path/ -> index.html,
// unknown paths -> 404.html with status 404. Used by Playwright and Lighthouse.
import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

import { securityHeaders } from './headers.mjs';

const dist = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist');
const port = Number(process.env.PORT ?? 4321);
const headers = securityHeaders();
const types = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css',
  '.js': 'text/javascript',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
  '.xml': 'application/xml',
  '.txt': 'text/plain',
};

function resolve(urlPath) {
  const clean = normalize(decodeURIComponent(urlPath.split('?')[0])).replace(/^(\.\.[/\\])+/, '');
  let file = join(dist, clean);
  if (!file.startsWith(dist)) return null;
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  else if (!extname(file) && existsSync(`${file}/index.html`)) file = `${file}/index.html`;
  return existsSync(file) ? file : null;
}

createServer((req, res) => {
  const file = resolve(req.url ?? '/');
  const target = file ?? join(dist, '404.html');
  res.writeHead(file ? 200 : 404, {
    ...headers,
    'content-type': types[extname(target)] ?? 'application/octet-stream',
  });
  createReadStream(target).pipe(res);
}).listen(port, () => console.log(`Serving ${dist} on http://localhost:${port}`));
