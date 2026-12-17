// @ts-check
import astro from 'eslint-plugin-astro';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  {
    ignores: [
      '**/dist/**',
      '**/generated/**',
      '**/.astro/**',
      '**/node_modules/**',
      '**/.lighthouseci/**',
      'infra/**',
      '.venv/**',
    ],
  },
  ...tseslint.configs.recommended,
  ...astro.configs.recommended,
);
