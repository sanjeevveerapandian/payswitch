// "Make a payment": pick payer and payee, type an amount, Pay. After paying, the payment's steps
// keep updating from the live feed, so Ravi's ₹200 is seen going DEBITED > CREDIT_SENT > SUCCESS.
import { useState, type FormEvent } from 'react';
import { ApiError, api, errorText } from '../lib/api';
import { CUSTOMERS } from '../lib/demo';
import { amountError } from '../lib/money';
import type { Rows } from '../lib/live';
import type { PayResult } from '../lib/types';
import { Card } from './Card';
import { PaymentPath } from './PaymentPath';
import { StatusBadge } from './StatusBadge';
import { IconArrow } from './icons';

interface Props {
  live: Rows;
  onOpen: (txnId: string) => void;
}

export function PayForm({ live, onOpen }: Props) {
  const [payer, setPayer] = useState('ravi@banka');
  const [payee, setPayee] = useState('anu@bankb');
  const [amount, setAmount] = useState('200');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PayResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function submit(ev: FormEvent) {
    ev.preventDefault();                      // stay on the page: the browser must not reload it
    setResult(null);
    if (payer === payee) { setError('Payer and payee must be different.'); return; }
    const bad = amountError(amount);
    if (bad) { setError(bad); return; }
    setError(null);
    setBusy(true);
    try {
      setResult(await api.pay(payer, payee, amount.trim()));
    } catch (e) {
      // A 429 is the gateway's rate limit; its message already says to wait.
      setError(errorText(e));
      const txnId = e instanceof ApiError ? (e.body?.txnId as string | undefined) : undefined;
      if (txnId) setResult({ txnId, state: 'FAILED' });
    } finally {
      setBusy(false);
    }
  }

  const tracked = result ? live.get(result.txnId) : undefined;
  const state = tracked?.state ?? result?.state;

  return (
    <Card title="Make a payment" subtitle="Through the PSP, the switch and two banks, like a real UPI payment.">
      <form className="pay-form" onSubmit={submit} noValidate>
        <div className="pay-parties">
          <label className="field">
            <span>From</span>
            <select value={payer} onChange={e => setPayer(e.target.value)}>
              {CUSTOMERS.map(c => <option key={c.vpa} value={c.vpa}>{c.name} · {c.bank}</option>)}
            </select>
          </label>
          <span className="pay-arrow" aria-hidden="true"><IconArrow /></span>
          <label className="field">
            <span>To</span>
            <select value={payee} onChange={e => setPayee(e.target.value)}>
              {CUSTOMERS.map(c => <option key={c.vpa} value={c.vpa}>{c.name} · {c.bank}</option>)}
            </select>
          </label>
        </div>
        <label className="field">
          <span>Amount</span>
          <div className="amount-input">
            <span aria-hidden="true">₹</span>
            <input value={amount} onChange={e => setAmount(e.target.value)} inputMode="decimal"
                   autoComplete="off" aria-describedby="amount-hint" aria-label="Amount in rupees" />
          </div>
          <small id="amount-hint">Up to ₹1,00,000, at most two decimals.</small>
        </label>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? 'Paying…' : 'Pay'}
        </button>
      </form>

      <div aria-live="polite">
        {error && <p className="msg msg-error">{error}</p>}
        {result && state && (
          <div className="pay-result">
            <div className="pay-result-head">
              <StatusBadge state={state} />
              <button type="button" className="link mono" onClick={() => onOpen(result.txnId)}>
                {result.txnId.slice(0, 18)}…
              </button>
            </div>
            {tracked && <PaymentPath path={tracked.path} />}
            {result.reason && !tracked && <p className="muted">{result.reason}</p>}
          </div>
        )}
      </div>
    </Card>
  );
}
