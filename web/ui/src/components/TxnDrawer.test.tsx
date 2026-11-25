import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TxnDrawer } from './TxnDrawer';
import { fakeFetch } from '../test/fakeFetch';

afterEach(() => vi.unstubAllGlobals());

const details = {
  txnId: 'TXN1', payerVpa: 'ravi@banka', payeeVpa: 'anu@bankb', payerBank: 'BANKA', payeeBank: 'BANKB',
  amount: 20000, state: 'SUCCESS', reason: 'CREDIT_OK',
  events: [
    { fromState: null, toState: 'INITIATED', reason: 'CREATED', at: '2026-01-01T10:00:00.000Z' },
    { fromState: 'INITIATED', toState: 'DEBITED', reason: 'DEBIT_OK', at: '2026-01-01T10:00:00.060Z' },
    { fromState: 'DEBITED', toState: 'SUCCESS', reason: 'CREDIT_OK', at: '2026-01-01T10:00:00.130Z' },
  ],
};

describe('TxnDrawer', () => {
  it("loads a payment and shows its timeline with each step's time", async () => {
    const calls = fakeFetch({ 'GET /api/switch/txns/TXN1': { body: details } });
    render(<TxnDrawer txnId="TXN1" onClose={vi.fn()} />);

    expect(await screen.findByText('₹200.00')).toBeInTheDocument();
    expect(calls[0].url).toBe('/api/switch/txns/TXN1');
    expect(screen.getByText('Ravi')).toBeInTheDocument();
    expect(screen.getByText("Anu's shop")).toBeInTheDocument();
    expect(screen.getByText('DEBIT_OK')).toBeInTheDocument();
    expect(screen.getByText('+60 ms')).toBeInTheDocument();
    expect(screen.getByText('+130 ms')).toBeInTheDocument();
  });

  it('shows the error when the payment is not found', async () => {
    fakeFetch({ 'GET /api/switch/txns/NOPE': { status: 404, body: { detail: 'No payment NOPE' } } });
    render(<TxnDrawer txnId="NOPE" onClose={vi.fn()} />);
    expect(await screen.findByText('No payment NOPE')).toBeInTheDocument();
  });

  it('closes with its button', async () => {
    fakeFetch({ 'GET /api/switch/txns/TXN1': { body: details } });
    const onClose = vi.fn();
    render(<TxnDrawer txnId="TXN1" onClose={onClose} />);
    await userEvent.setup().click(screen.getByRole('button', { name: 'Close' }));
    expect(onClose).toHaveBeenCalled();
  });
});
