// The admin page: only reachable after the admin log in. Every call here also goes through the
// gateway's password check, so hiding this page is convenience, not security.
import { useState } from 'react';
import { Card } from '../components/Card';
import { IconExternal } from '../components/icons';
import { ChaosPanel } from './admin/ChaosPanel';
import { LoadPanel } from './admin/LoadPanel';
import { OpsPanel } from './admin/OpsPanel';
import { SettlementView } from './admin/SettlementView';

export function Admin({ isAdmin, onLogin }: { isAdmin: boolean; onLogin: () => void }) {
  const [settled, setSettled] = useState(0);

  if (!isAdmin) {
    return (
      <Card title="Admin" subtitle="Chaos, bulk load, recon, settlement and Grafana need the admin password.">
        <button type="button" className="btn btn-primary" onClick={onLogin}>Admin log in</button>
      </Card>
    );
  }

  return (
    <div className="stack">
      <ChaosPanel />
      <div className="grid-2">
        <LoadPanel />
        <OpsPanel onSettled={() => setSettled(n => n + 1)} />
      </div>
      <SettlementView refreshKey={settled} />
      <Card title="Monitoring" subtitle="The PaySwitch Grafana dashboard, built from the services' Prometheus metrics.">
        <a className="btn btn-secondary" href="/grafana/" target="_blank" rel="noopener">
          Open Grafana dashboard <IconExternal />
        </a>
      </Card>
    </div>
  );
}
