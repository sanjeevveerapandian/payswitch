// The five failure scenarios. Each one sets up ONE failure, makes ONE real payment through the
// normal code, and cleans up after itself. The switch runs one at a time for everybody, so a second
// visitor gets "Busy ... try again in a few seconds" (HTTP 429) instead of mixing two failures.
import { useState } from 'react';
import { api, errorText } from '../lib/api';
import { SCENARIOS } from '../lib/demo';
import type { Rows } from '../lib/live';
import type { LiveTxn, PayResult, ReconResult } from '../lib/types';
import { Card } from '../components/Card';
import { LiveFeed } from '../components/LiveFeed';
import { PaymentPath } from '../components/PaymentPath';
import { StatusBadge } from '../components/StatusBadge';
import { IconPlay } from '../components/icons';

interface Props {
  live: { txns: LiveTxn[]; byId: Rows; connected: boolean };
  isAdmin: boolean;
  onOpen: (txnId: string) => void;
}

export function Scenarios({ live, isAdmin, onOpen }: Props) {
  const [running, setRunning] = useState<string | null>(null);
  const [ran, setRan] = useState<string | null>(null);
  const [result, setResult] = useState<PayResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recon, setRecon] = useState<ReconResult | string | null>(null);

  async function run(name: string) {
    setRunning(name);
    setRan(name);
    setResult(null);
    setError(null);
    setRecon(null);
    try {
      setResult(await api.scenario(name));
    } catch (e) {
      setError(errorText(e));
    } finally {
      setRunning(null);
    }
  }

  async function runRecon() {
    setRecon('Reconciling the last 24 hours…');
    const to = new Date();
    try {
      setRecon(await api.recon(new Date(to.getTime() - 24 * 3600 * 1000), to));
    } catch (e) {
      setRecon(errorText(e));
    }
  }

  const tracked = result ? live.byId.get(result.txnId) : undefined;
  const title = SCENARIOS.find(s => s.name === ran)?.title;

  return (
    <div className="grid-2">
      <div className="stack">
        <Card title="Failure scenarios"
              subtitle="Each one makes a real payment with one failure set up on purpose. One runs at a time for everyone.">
          <ul className="scenarios">
            {SCENARIOS.map(s => (
              <li key={s.name} className={`scenario scenario-${s.tone}`}>
                <div className="scenario-text">
                  <p className="scenario-title">{s.title} <span className="chip">{s.duration}</span></p>
                  <p className="muted">{s.text}</p>
                </div>
                <button type="button" className="btn btn-secondary" disabled={running !== null}
                        onClick={() => run(s.name)} aria-label={`Run ${s.title}`}>
                  <IconPlay /> {running === s.name ? 'Running…' : 'Run'}
                </button>
              </li>
            ))}
          </ul>
        </Card>

        {(running || result || error) && (
          <Card title={title ? `Result: ${title}` : 'Result'}>
            <div aria-live="polite">
              {running && <p className="muted">Running… the payment appears in the live list as it moves.</p>}
              {error && <p className="msg msg-error">{error}</p>}
              {result && (
                <div className="stack-sm">
                  <div className="pay-result-head">
                    <StatusBadge state={tracked?.state ?? result.state} />
                    <button type="button" className="link mono" onClick={() => onOpen(result.txnId)}>
                      {result.txnId.slice(0, 18)}…
                    </button>
                  </div>
                  {tracked && <PaymentPath path={tracked.path} />}
                  {result.explanation && <p className="explain">{result.explanation}</p>}
                  {ran === 'credit-unknown-deemed' && isAdmin && (
                    <button type="button" className="btn btn-primary" onClick={runRecon}>Run recon now</button>
                  )}
                  {recon && (typeof recon === 'string'
                    ? <p className="muted">{recon}</p>
                    : <p>Recon run {recon.runId}: <strong>{recon.status}</strong></p>)}
                </div>
              )}
            </div>
          </Card>
        )}
      </div>

      <LiveFeed txns={live.txns} connected={live.connected} onOpen={onOpen} limit={12} />
    </div>
  );
}
