// The navigation: a sidebar on wide screens, a row of tabs under the header on phones (styles.css
// decides which; this is the same list of links). Admin appears only after the admin log in.
import type { ReactNode } from 'react';
import type { Page } from '../hooks/useRoute';
import { IconBolt, IconCode, IconLedger, IconOverview, IconShield } from './icons';

const ITEMS: { page: Page; label: string; icon: ReactNode; admin?: boolean }[] = [
  { page: 'overview', label: 'Overview', icon: <IconOverview /> },
  { page: 'scenarios', label: 'Scenarios', icon: <IconBolt /> },
  { page: 'ledger', label: 'Ledger', icon: <IconLedger /> },
  { page: 'admin', label: 'Admin', icon: <IconShield />, admin: true },
];

export const REPO_URL = 'https://github.com/sanjeevveerapandian/payswitch';

export function Sidebar({ page, isAdmin }: { page: Page; isAdmin: boolean }) {
  return (
    <aside className="sidebar">
      <a className="brand" href="#/overview">
        <img src="/favicon.svg" alt="" width={32} height={32} />
        <span>PaySwitch</span>
      </a>
      <nav aria-label="Pages">
        <ul className="nav">
          {ITEMS.filter(i => !i.admin || isAdmin).map(i => (
            <li key={i.page}>
              <a href={`#/${i.page}`} className={`nav-link${page === i.page ? ' active' : ''}`}
                 aria-current={page === i.page ? 'page' : undefined}>
                {i.icon}<span>{i.label}</span>
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="sidebar-foot">
        <a className="nav-link" href={REPO_URL} target="_blank" rel="noopener"><IconCode /><span>Source code</span></a>
        <p>Simulator only: no real money, no real banks.</p>
      </div>
    </aside>
  );
}
