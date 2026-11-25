// The whole app: the layout (sidebar + top bar + page) and the state every page shares. The live
// connection and the money poll live HERE, once, so switching pages never opens a second stream.
import { useState } from 'react';
import { useAdmin } from './hooks/useAdmin';
import { useLiveTxns } from './hooks/useLiveTxns';
import { useMoneySummary } from './hooks/useMoneySummary';
import { useRoute, type Page } from './hooks/useRoute';
import { useTheme } from './hooks/useTheme';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { TxnDrawer } from './components/TxnDrawer';
import { Admin } from './pages/Admin';
import { Ledger } from './pages/Ledger';
import { Overview } from './pages/Overview';
import { Scenarios } from './pages/Scenarios';

const TITLES: Record<Page, string> = {
  overview: 'Overview',
  scenarios: 'Failure scenarios',
  ledger: 'Ledger',
  admin: 'Admin',
};

export function App() {
  const [page] = useRoute();
  const [theme, toggleTheme] = useTheme();
  const admin = useAdmin();
  const live = useLiveTxns();
  const money = useMoneySummary();
  const [openTxn, setOpenTxn] = useState<string | null>(null);

  return (
    <div className="shell">
      <a className="skip" href="#main">Skip to content</a>
      <Sidebar page={page} isAdmin={admin.isAdmin} />
      <div className="main-col">
        <TopBar title={TITLES[page]} theme={theme} onTheme={toggleTheme} admin={admin} />
        <main id="main" className="content">
          {page === 'overview' && <Overview money={money} live={live} onOpen={setOpenTxn} />}
          {page === 'scenarios' && <Scenarios live={live} isAdmin={admin.isAdmin} onOpen={setOpenTxn} />}
          {page === 'ledger' && <Ledger money={money} isAdmin={admin.isAdmin} />}
          {page === 'admin' && <Admin isAdmin={admin.isAdmin} onLogin={admin.login} />}
        </main>
        <footer className="footer">
          PaySwitch is a learning project and a simulator: no real money moves. Not affiliated with NPCI or any bank.
        </footer>
      </div>
      <TxnDrawer txnId={openTxn} onClose={() => setOpenTxn(null)} />
    </div>
  );
}
