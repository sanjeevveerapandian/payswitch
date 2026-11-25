// The live list of the latest payments. Each row is a button: selecting it opens the full history.
import { displayName } from '../lib/demo';
import { formatPaise } from '../lib/money';
import type { LiveTxn } from '../lib/types';
import { Card } from './Card';
import { PaymentPath } from './PaymentPath';
import { StatusBadge } from './StatusBadge';

interface Props {
  txns: LiveTxn[];
  connected: boolean;
  onOpen: (txnId: string) => void;
  limit?: number;
}

function time(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

export function LiveFeed({ txns, connected, onOpen, limit = 50 }: Props) {
  const shown = txns.slice(0, limit);
  return (
    <Card
      title="Live transactions"
      subtitle="States change as the banks answer. Select a payment for its full history."
      action={<span className={`live ${connected ? 'live-on' : 'live-off'}`}>{connected ? 'Live' : 'Reconnecting…'}</span>}
      className="feed-card"
    >
      {shown.length === 0 ? (
        <p className="empty">No payments yet. Make one, or run a scenario.</p>
      ) : (
        <ul className="feed">
          {shown.map(t => (
            <li key={t.txnId}>
              <button type="button" className="feed-row" onClick={() => onOpen(t.txnId)}
                      aria-label={`${displayName(t.payerVpa)} pays ${displayName(t.payeeVpa)} ${formatPaise(t.amount)}, ${t.state}`}>
                <span className="avatar" aria-hidden="true">{displayName(t.payerVpa).charAt(0)}</span>
                <span className="feed-main">
                  <span className="feed-who">{displayName(t.payerVpa)} <span className="muted">to</span> {displayName(t.payeeVpa)}</span>
                  <span className="feed-meta">{time(t.createdAt)} · <span className="mono">{t.txnId.slice(0, 12)}…</span></span>
                  <PaymentPath path={t.path} compact />
                </span>
                <span className="feed-side">
                  <span className="feed-amount">{formatPaise(t.amount)}</span>
                  <StatusBadge state={t.state} />
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
