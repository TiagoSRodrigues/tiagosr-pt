// Serves dist/ the way CloudFront will for app.tiagosr.pt: same security headers, files as
// they are, and index.html for every other path (the app routes in the browser). Used by
// Playwright.
import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

import { securityHeaders } from '../../landing/scripts/headers.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'dist');
const port = Number(process.env.PORT ?? 5173);
const headers = securityHeaders(join(root, 'security-headers.json'));
const types = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css',
  '.js': 'text/javascript',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.txt': 'text/plain',
};

createServer((req, res) => {
  const path = normalize(decodeURIComponent((req.url ?? '/').split('?')[0])).replace(
    /^(\.\.[/\\])+/,
    '',
  );
  let file = join(dist, path);
  const isFile = file.startsWith(dist) && existsSync(file) && statSync(file).isFile();
  if (!isFile) {
    if (extname(path)) {
      res.writeHead(404, headers).end();
      return;
    }
    file = join(dist, 'index.html');
  }
  res.writeHead(200, {
    ...headers,
    'content-type': types[extname(file)] ?? 'application/octet-stream',
  });
  createReadStream(file).pipe(res);
}).listen(port, () => console.log(`Serving ${dist} on http://localhost:${port}`));
