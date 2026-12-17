/**
 * Writes generated/tokens.json and generated/tokens.css from src/source.ts.
 * With --check, fails instead if the committed files are out of date (CI).
 */
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { buildCss, buildJson, buildTokens } from '../src/build.ts';

const outDir = join(dirname(fileURLToPath(import.meta.url)), '..', 'generated');
const tokens = buildTokens();
const files = { 'tokens.json': buildJson(tokens), 'tokens.css': buildCss(tokens) };

if (process.argv.includes('--check')) {
  const stale = Object.entries(files).filter(([name, content]) => {
    try {
      return readFileSync(join(outDir, name), 'utf8') !== content;
    } catch {
      return true;
    }
  });
  if (stale.length) {
    console.error(`Out of date: ${stale.map(([n]) => n).join(', ')}. Run \`pnpm tokens\`.`);
    process.exit(1);
  }
  console.log('Design tokens are up to date.');
} else {
  mkdirSync(outDir, { recursive: true });
  for (const [name, content] of Object.entries(files)) writeFileSync(join(outDir, name), content);
  console.log(`Wrote ${Object.keys(files).join(', ')} to ${outDir}`);
}
