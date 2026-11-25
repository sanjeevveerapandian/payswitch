// Which page is shown, read from the address bar's "#": /#/scenarios, /#/ledger, /#/admin.
// A hash needs no router library and no nginx change: the server always sends the same index.html,
// and the back button and shared links still work.
import { useEffect, useState } from 'react';

export const PAGES = ['overview', 'scenarios', 'ledger', 'admin'] as const;
export type Page = (typeof PAGES)[number];

function read(): Page {
  const name = window.location.hash.replace(/^#\/?/, '');
  return (PAGES as readonly string[]).includes(name) ? (name as Page) : 'overview';
}

export function useRoute(): [Page, (page: Page) => void] {
  const [page, setPage] = useState<Page>(read);
  useEffect(() => {
    const onChange = () => setPage(read());
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  const go = (next: Page) => { window.location.hash = `/${next}`; };
  return [page, go];
}
