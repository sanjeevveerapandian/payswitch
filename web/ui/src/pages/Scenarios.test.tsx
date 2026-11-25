import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Scenarios } from './Scenarios';
import { fakeFetch } from '../test/fakeFetch';

afterEach(() => vi.unstubAllGlobals());

const live = { txns: [], byId: new Map(), connected: true };

describe('Scenarios', () => {
  it('lists the five scenarios', () => {
    render(<Scenarios live={live} isAdmin={false} onOpen={vi.fn()} />);
    const list = screen.getByRole('list', { name: '' });
    expect(within(list).getAllByRole('button')).toHaveLength(5);
  });

  it('runs one and shows the explanation from the switch', async () => {
    const calls = fakeFetch({ 'POST /api/switch/admin/scenario/credit-unknown-deemed': { body: {
      txnId: 'TXNABC', state: 'DEEMED_APPROVED', reason: 'CREDIT_UNKNOWN',
      explanation: 'Bank B never confirmed the credit, so the payment is DEEMED_APPROVED.' } } });
    render(<Scenarios live={live} isAdmin={false} onOpen={vi.fn()} />);

    await userEvent.setup().click(screen.getByRole('button', { name: 'Run Credit unknown' }));

    expect(calls[0]).toMatchObject({ method: 'POST', url: '/api/switch/admin/scenario/credit-unknown-deemed' });
    expect(await screen.findByText(/never confirmed the credit/)).toBeInTheDocument();
    expect(screen.getByText('Deemed approved')).toBeInTheDocument();
    // Recon is an admin action: no button for a visitor.
    expect(screen.queryByRole('button', { name: 'Run recon now' })).not.toBeInTheDocument();
  });

  it('offers "Run recon now" to an admin after the credit-unknown scenario', async () => {
    fakeFetch({
      'POST /api/switch/admin/scenario/credit-unknown-deemed': { body: { txnId: 'T', state: 'DEEMED_APPROVED' } },
      'POST /api/admin/switch/admin/recon/run*': { body: { runId: 7, status: 'COMPLETED', counts: {} } },
    });
    const user = userEvent.setup();
    render(<Scenarios live={live} isAdmin onOpen={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: 'Run Credit unknown' }));
    await user.click(await screen.findByRole('button', { name: 'Run recon now' }));
    expect(await screen.findByText(/Recon run 7/)).toHaveTextContent('COMPLETED');
  });

  it('shows the busy message when another visitor is running one', async () => {
    fakeFetch({ 'POST /api/switch/admin/scenario/happy': { status: 429, body: {
      status: 429, detail: 'Busy: the "switch-crash" scenario is running. Try again in a few seconds.' } } });
    render(<Scenarios live={live} isAdmin={false} onOpen={vi.fn()} />);
    await userEvent.setup().click(screen.getByRole('button', { name: 'Run Happy path' }));
    expect(await screen.findByText(/Try again in a few seconds/)).toBeInTheDocument();
    // And every button works again afterwards.
    expect(screen.getByRole('button', { name: 'Run Happy path' })).toBeEnabled();
  });
});
