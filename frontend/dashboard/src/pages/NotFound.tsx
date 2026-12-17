import { Link } from 'react-router';

import { PageTitle } from '../components/ui.tsx';

export function NotFound() {
  return (
    <>
      <PageTitle lead="That page does not exist, or you do not have access to it.">
        Not found
      </PageTitle>
      <Link to="/" className="text-primary underline">
        Back home
      </Link>
    </>
  );
}
