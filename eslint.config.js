// @ts-check
import astro from 'eslint-plugin-astro';
import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  {
    ignores: [
      '**/dist/**',
      '**/generated/**',
      '**/.astro/**',
      '**/node_modules/**',
      '**/.lighthouseci/**',
      '**/test-results/**',
      '**/playwright-report/**',
      'frontend/packages/api-client/src/schema.ts',
      'infra/**',
      '.venv/**',
    ],
  },
  ...tseslint.configs.recommended,
  ...astro.configs.recommended,
  { files: ['frontend/dashboard/**/*.{ts,tsx}'], ...reactHooks.configs.flat.recommended },
);
