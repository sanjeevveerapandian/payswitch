import { describe, expect, it } from 'vitest';
import { MAX_ROWS, applyEvents, fromSnapshot, newestFirst, stateLabel, stateTone } from './live';
import type { LiveTxn, TxnEvent } from './types';

const ev = (txnId: string, to: string, at: string): TxnEvent =>
  ({ txnId, payerVpa: 'ravi@banka', payeeVpa: 'anu@bankb', amount: 20000, to, reason: to, at });

describe('the live monitor data', () => {
  it('builds a new row from its first event and follows its state', () => {
    let rows = applyEvents(new Map(), [ev('T1', 'INITIATED', '2026-01-01T10:00:00.000Z')]);
    rows = applyEvents(rows, [ev('T1', 'DEBIT_SENT', '2026-01-01T10:00:00.010Z'),
                              ev('T1', 'DEBITED', '2026-01-01T10:00:00.050Z')]);
    const t = rows.get('T1')!;
    expect(t.state).toBe('DEBITED');
    expect(t.path.map(s => s.state)).toEqual(['INITIATED', 'DEBIT_SENT', 'DEBITED']);
    expect(t.amount).toBe(20000);
  });

  it('ignores an event it has already seen (the snapshot and a batch can overlap)', () => {
    const snap: LiveTxn = { txnId: 'T1', payerVpa: 'ravi@banka', payeeVpa: 'anu@bankb', amount: 20000,
      state: 'SUCCESS', createdAt: '2026-01-01T10:00:00.000Z',
      path: [{ state: 'INITIATED', reason: 'CREATED', at: '2026-01-01T10:00:00.000Z' },
             { state: 'SUCCESS', reason: 'CREDIT_OK', at: '2026-01-01T10:00:00.100Z' }] };
    const rows = applyEvents(fromSnapshot([snap]), [ev('T1', 'SUCCESS', '2026-01-01T10:00:00.100Z')]);
    expect(rows.get('T1')!.path).toHaveLength(2);
  });

  it('never changes the old map: React sees a new one and re-renders', () => {
    const before = applyEvents(new Map(), [ev('T1', 'INITIATED', '2026-01-01T10:00:00.000Z')]);
    const after = applyEvents(before, [ev('T1', 'DEBITED', '2026-01-01T10:00:01.000Z')]);
    expect(after).not.toBe(before);
    expect(before.get('T1')!.path).toHaveLength(1);
  });

  it('lists the newest first and keeps only the newest 50', () => {
    const events = Array.from({ length: MAX_ROWS + 10 }, (_, i) =>
      ev(`T${i}`, 'INITIATED', new Date(Date.UTC(2026, 0, 1, 10, 0, i)).toISOString()));
    const rows = applyEvents(new Map(), events);
    expect(rows.size).toBe(MAX_ROWS);
    const list = newestFirst(rows);
    expect(list[0].txnId).toBe(`T${MAX_ROWS + 9}`);
    expect(rows.has('T0')).toBe(false);
  });

  it('gives every state a colour group and a readable label', () => {
    expect(stateTone('SUCCESS')).toBe('success');
    expect(stateTone('FAILED')).toBe('danger');
    expect(stateTone('DEEMED_APPROVED')).toBe('warning');
    expect(stateTone('CREDIT_SENT')).toBe('progress');
    expect(stateLabel('CREDIT_SENT')).toBe('Credit sent');
    expect(stateLabel('DEEMED_APPROVED')).toBe('Deemed approved');
  });
});
