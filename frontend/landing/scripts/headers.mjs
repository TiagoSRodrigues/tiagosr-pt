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

/** @param {string} [configPath] security-headers.json of the site (default: the landing page). */
export function securityHeaders(configPath = join(here, '..', 'security-headers.json')) {
  const config = JSON.parse(readFileSync(configPath, 'utf8'));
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
