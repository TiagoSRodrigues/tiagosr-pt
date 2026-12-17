import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { useAuth } from '../auth/AuthProvider.tsx';
import { Alert, Spinner } from '../components/ui.tsx';

/** Managed Login sends people back here with a code; exchange it, then go on. */
export function Callback() {
  const { completeSignIn } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState(false);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return; // React's strict mode runs effects twice; a code works once.
    started.current = true;
    completeSignIn()
      .then((to) => navigate(to, { replace: true }))
      .catch(() => setError(true));
  }, [completeSignIn, navigate]);

  return (
    <main id="main" className="grid min-h-dvh place-items-center p-4">
      {error ? (
        <Alert tone="error">
          Sign-in did not finish.{' '}
          <Link to="/signin" className="underline">
            Try again
          </Link>
          .
        </Alert>
      ) : (
        <Spinner label="Signing you in" />
      )}
    </main>
  );
}
