// The live monitor's data, as PURE functions: (old rows, message) -> new rows. No React, no network,
// so they are easy to test, and React re-renders because each call returns a NEW Map.
import type { LiveTxn, TxnEvent } from './types';

export const MAX_ROWS = 50;
export const FINAL_STATES = ['SUCCESS', 'FAILED', 'REVERSED'];

export type Rows = Map<string, LiveTxn>;

/** "snapshot": sent once per connection, the newest payments straight from the database. */
export function fromSnapshot(list: LiveTxn[]): Rows {
  return trim(new Map(list.map(t => [t.txnId, { ...t, path: t.path ?? [] }])));
}

/**
 * "txns": a batch of committed state changes. Safe to receive twice (the snapshot and a batch may
 * overlap, and EventSource reconnects): a state never repeats within one payment, so a step that is
 * already in the path is skipped. Ravi's payment going DEBITED -> CREDIT_SENT adds one step, once.
 */
export function applyEvents(rows: Rows, events: TxnEvent[]): Rows {
  const next = new Map(rows);
  for (const e of events) {
    const old = next.get(e.txnId);
    const row: LiveTxn = old
      ? { ...old, path: [...old.path] }
      : { txnId: e.txnId, payerVpa: e.payerVpa, payeeVpa: e.payeeVpa, amount: e.amount,
          state: e.to, createdAt: e.at, path: [] };
    if (!row.path.some(step => step.state === e.to)) {
      row.path.push({ state: e.to, reason: e.reason, at: e.at });
      row.state = e.to;
    }
    next.set(e.txnId, row);
  }
  return trim(next);
}

/** Newest first. ISO-8601 timestamps sort correctly as text. */
export function newestFirst(rows: Rows): LiveTxn[] {
  return [...rows.values()].sort((a, b) => b.createdAt.localeCompare(a.createdAt));
}

/** Keep only the newest MAX_ROWS, so a long-open tab does not grow forever. */
function trim(rows: Rows): Rows {
  if (rows.size <= MAX_ROWS) return rows;
  return new Map(newestFirst(rows).slice(0, MAX_ROWS).map(t => [t.txnId, t]));
}

/** How a state looks: its colour group and a friendly label. */
export function stateTone(state: string): 'success' | 'danger' | 'warning' | 'neutral' | 'progress' {
  switch (state) {
    case 'SUCCESS': return 'success';
    case 'FAILED': return 'danger';
    case 'DEEMED_APPROVED': return 'warning';
    case 'REVERSED': return 'neutral';
    default: return 'progress';
  }
}

export function stateLabel(state: string): string {
  return state === 'DEEMED_APPROVED' ? 'Deemed approved' : state.charAt(0) + state.slice(1).toLowerCase().replace(/_/g, ' ');
}
