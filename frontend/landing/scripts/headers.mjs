// Builds the response headers from security-headers.json, adding a sha256 source to
// script-src for each inline script. The CDK web stack does the same in Python.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(here, '..', '..', '..');

export function scriptHash(path) {
  const content = readFileSync(join(repoRoot, path));
  return `'sha256-${createHash('sha256').update(content).digest('base64')}'`;
}

export function securityHeaders() {
  const config = JSON.parse(readFileSync(join(here, '..', 'security-headers.json'), 'utf8'));
  const directives = structuredClone(config.contentSecurityPolicy);
  directives['script-src'].push(...config.inlineScripts.map(scriptHash));
  const csp = Object.entries(directives)
    .map(([name, values]) => [name, ...values].join(' '))
    .join('; ');
  return {
    'content-security-policy': csp,
    'strict-transport-security': config.strictTransportSecurity,
    'x-content-type-options': 'nosniff',
    'x-frame-options': 'DENY',
    'referrer-policy': config.referrerPolicy,
    'permissions-policy': config.permissionsPolicy,
    'cross-origin-opener-policy': config.crossOriginOpenerPolicy,
  };
}
