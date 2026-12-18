import './styles.css';

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { App } from './App.tsx';
import { loadConfig } from './config.ts';

const root = createRoot(document.getElementById('root') as HTMLElement);

loadConfig()
  .then((config) =>
    root.render(
      <StrictMode>
        <App config={config} />
      </StrictMode>,
    ),
  )
  .catch(() => {
    root.render(
      <main id="main" className="grid min-h-dvh place-items-center p-4">
        <p role="alert">The dashboard could not start. Reload the page to try again.</p>
      </main>,
    );
  });
