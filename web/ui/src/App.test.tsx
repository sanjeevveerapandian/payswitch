import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { App } from './App';
import { fakeFetch } from './test/fakeFetch';

/** A pretend EventSource the test can push messages through. */
class FakeEventSource {
  static last: FakeEventSource | null = null;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  listeners: Record<string, (ev: MessageEvent) => void> = {};
  closed = false;
  constructor(readonly url: string) { FakeEventSource.last = this; }
  addEventListener(type: string, fn: (ev: MessageEvent) => void) { this.listeners[type] = fn; }
  close() { this.closed = true; }
  push(type: string, data: unknown) { this.listeners[type]?.(new MessageEvent(type, { data: JSON.stringify(data) })); }
}

const summary = { banks: [], customerMoney: 1750000, inTransit: 0, total: 1750000, txnsByState: {} };

beforeEach(() => {
  vi.stubGlobal('EventSource', FakeEventSource);
  window.location.hash = '';
  sessionStorage.clear();
});
afterEach(() => vi.unstubAllGlobals());

describe('App', () => {
  it('shows a payment from the live stream, with names instead of addresses', async () => {
    fakeFetch({ 'GET /api/switch/admin/money-summary': { body: summary } });
    render(<App />);
    const es = FakeEventSource.last!;
    expect(es.url).toBe('/api/switch/events/txns');

    act(() => { es.onopen?.(); es.push('snapshot', []); });
    expect(screen.getByText('Live')).toBeInTheDocument();
    act(() => es.push('txns', [{ txnId: 'TXN9', payerVpa: 'ravi@banka', payeeVpa: 'anu@bankb', amount: 20000,
      to: 'INITIATED', reason: 'CREATED', at: '2026-01-01T10:00:00Z' }]));

    expect(screen.getByRole('button', { name: "Ravi pays Anu's shop ₹200.00, INITIATED" })).toBeInTheDocument();
    expect(await screen.findAllByText('₹17,500.00')).not.toHaveLength(0);
  });

  it('hides the Admin page until the admin log in succeeds', async () => {
    let allowed = false;
    fakeFetch({
      'GET /api/switch/admin/money-summary': { body: summary },
      'GET /api/admin/login': () => ({ status: allowed ? 200 : 401, body: { ok: allowed } }),
    });
    const user = userEvent.setup();
    render(<App />);
    expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Admin log in/ }));
    expect(await screen.findByText('Log in failed or cancelled')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument();

    allowed = true;
    await user.click(screen.getByRole('button', { name: /Admin log in/ }));
    expect(await screen.findByRole('link', { name: 'Admin' })).toBeInTheDocument();
    expect(sessionStorage.getItem('payswitch.admin')).toBe('1');

    await user.click(screen.getByRole('button', { name: 'Hide' }));
    expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument();
  });

  it('closes the live connection when the app goes away', () => {
    fakeFetch({ 'GET /api/switch/admin/money-summary': { body: summary } });
    const { unmount } = render(<App />);
    const es = FakeEventSource.last!;
    unmount();
    expect(es.closed).toBe(true);
  });
});
