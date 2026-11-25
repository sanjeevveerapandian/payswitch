import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { PayForm } from './PayForm';
import { fakeFetch } from '../test/fakeFetch';
import type { Rows } from '../lib/live';

afterEach(() => vi.unstubAllGlobals());

function setup(live: Rows = new Map()) {
  const onOpen = vi.fn();
  render(<PayForm live={live} onOpen={onOpen} />);
  return { onOpen, user: userEvent.setup() };
}

describe('PayForm', () => {
  it('sends Ravi -> Anu Rs 200 as the typed text and shows the result', async () => {
    const calls = fakeFetch({ 'POST /api/psp/pay': { body: { txnId: 'TXN123456789012345678', state: 'SUCCESS', reason: 'CREDIT_OK' } } });
    const { user, onOpen } = setup();

    await user.click(screen.getByRole('button', { name: 'Pay' }));

    expect(calls).toEqual([{ method: 'POST', url: '/api/psp/pay',
      body: { payerVpa: 'ravi@banka', payeeVpa: 'anu@bankb', amount: '200' } }]);
    expect(await screen.findByText('Success')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /TXN1234/ }));
    expect(onOpen).toHaveBeenCalledWith('TXN123456789012345678');
  });

  it('does not call the server when payer and payee are the same', async () => {
    const calls = fakeFetch({});
    const { user } = setup();
    await user.selectOptions(screen.getByRole('combobox', { name: 'To' }), 'ravi@banka');
    await user.click(screen.getByRole('button', { name: 'Pay' }));
    expect(screen.getByText('Payer and payee must be different.')).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  });

  it('checks the amount before sending it', async () => {
    const calls = fakeFetch({});
    const { user } = setup();
    const amount = screen.getByRole('textbox', { name: 'Amount in rupees' });
    await user.clear(amount);
    await user.type(amount, '10.555');
    await user.click(screen.getByRole('button', { name: 'Pay' }));
    expect(screen.getByText(/like 200 or 200.50/)).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  });

  it("shows the server's own message, like the gateway's rate limit", async () => {
    fakeFetch({ 'POST /api/psp/pay': { status: 429, body: { status: 429, title: 'Too Many Requests',
      detail: 'Too many requests from your address. Please wait a few seconds and try again.' } } });
    const { user } = setup();
    await user.click(screen.getByRole('button', { name: 'Pay' }));
    expect(await screen.findByText(/Please wait a few seconds/)).toBeInTheDocument();
  });

  it('follows the payment live after paying', async () => {
    fakeFetch({ 'POST /api/psp/pay': { body: { txnId: 'T1', state: 'DEBITED' } } });
    const live: Rows = new Map([['T1', { txnId: 'T1', payerVpa: 'ravi@banka', payeeVpa: 'anu@bankb', amount: 20000,
      state: 'SUCCESS', createdAt: '2026-01-01T10:00:00Z',
      path: [{ state: 'INITIATED', reason: 'CREATED', at: '2026-01-01T10:00:00Z' },
             { state: 'DEBITED', reason: 'DEBIT_OK', at: '2026-01-01T10:00:00Z' },
             { state: 'SUCCESS', reason: 'CREDIT_OK', at: '2026-01-01T10:00:00Z' }] }]]);
    const { user } = setup(live);
    await user.click(screen.getByRole('button', { name: 'Pay' }));
    // The live row (SUCCESS) wins over the PSP's answer (DEBITED), and its steps are shown.
    expect(await screen.findByText('Success', { selector: '.badge' })).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Payment steps' })).toHaveTextContent('InitiatedDebitedSuccess');
  });
});
