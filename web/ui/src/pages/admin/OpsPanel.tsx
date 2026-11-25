// The operator's buttons: reconcile, settle, and reseed the demo balances.
import { useState, type ReactNode } from 'react';
import { api, errorText } from '../../lib/api';
import { displayName } from '../../lib/demo';
import { formatPaise } from '../../lib/money';
import { Card } from '../../components/Card';
import { StatusBadge } from '../../components/StatusBadge';

export function OpsPanel({ onSettled }: { onSettled: () => void }) {
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<ReactNode>(null);

  async function act(waiting: string, work: () => Promise<ReactNode>) {
    setBusy(true);
    setOut(<p className="muted">{waiting}</p>);
    try {
      setOut(await work());
    } catch (e) {
      setOut(<p className="msg msg-error">{errorText(e)}</p>);
    } finally {
      setBusy(false);
    }
  }

  const recon = () => act('Reconciling the last 24 hours…', async () => {
    const to = new Date();
    const r = await api.recon(new Date(to.getTime() - 24 * 3600 * 1000), to);
    const counts = Object.entries(r.counts ?? {}).filter(([, n]) => n > 0);
    return (
      <div className="stack-sm">
        <p>Recon run {r.runId}: <strong>{r.status}</strong></p>
        {counts.length > 0 && <ul className="state-counts">{counts.map(([c, n]) => <li key={c}><span className="chip">{c}</span> <strong>{n}</strong></li>)}</ul>}
        {r.status === 'PARTIAL' && <p className="muted">Some payments were too new (under 10 s). Run it again in a moment.</p>}
      </div>
    );
  });

  const settle = () => act('Closing and settling the open cycle…', async () => {
    const r = await api.closeSettlement();
    onSettled();
    return <p>Cycle {r.cycleId}: <StatusBadge state={r.status === 'SETTLED' ? 'SUCCESS' : r.status} /> {r.failureReason ?? ''}</p>;
  });

  const reseed = () => act('Paying money back between the demo customers…', async () => {
    const r = await api.reseed();
    if (r.payments.length === 0) return <p>Everyone already has their starting balance. Nothing to do.</p>;
    return (
      <ul className="plain-list">
        {r.payments.map((p, i) => (
          <li key={i}>{displayName(p.from)} → {displayName(p.to)} {formatPaise(p.amount)} <StatusBadge state={p.state} /></li>
        ))}
      </ul>
    );
  });

  return (
    <Card title="Operations"
          subtitle="Reseed puts the six customers back to their starting balances with ordinary payments: no money is added. It also runs nightly at 03:30 IST.">
      <div className="row">
        <button type="button" className="btn btn-secondary" onClick={recon} disabled={busy}>Run recon</button>
        <button type="button" className="btn btn-secondary" onClick={settle} disabled={busy}>Close settlement</button>
        <button type="button" className="btn btn-secondary" onClick={reseed} disabled={busy}>Reseed demo balances</button>
      </div>
      <div className="ops-out" aria-live="polite">{out}</div>
    </Card>
  );
}
