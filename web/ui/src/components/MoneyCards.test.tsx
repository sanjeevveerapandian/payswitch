import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MoneyCards } from './MoneyCards';
import type { Money } from '../hooks/useMoneySummary';

const summary = {
  banks: [], customerMoney: 1750000, inTransit: 0, total: 1750000,
  txnsByState: { SUCCESS: 3, FAILED: 1 },
};

describe('MoneyCards', () => {
  it('shows the total and says it has not changed', () => {
    render(<MoneyCards money={{ summary, error: null, drift: 0n, acceptDrift: vi.fn() }} />);
    expect(screen.getAllByText('₹17,500.00')).toHaveLength(2);     // total and customer balances
    expect(screen.getByText(/Unchanged since you opened this page/)).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText('3 succeeded')).toBeInTheDocument();
  });

  it('raises an alarm when money was created or destroyed', async () => {
    const acceptDrift = vi.fn();
    const money: Money = { summary: { ...summary, total: 1750100 }, error: null, drift: 100n, acceptDrift };
    render(<MoneyCards money={money} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Changed by ₹1.00: money was created or destroyed!');
    await userEvent.setup().click(screen.getByRole('button', { name: 'Accept new total' }));
    expect(acceptDrift).toHaveBeenCalled();
  });

  it('says so when the summary cannot be loaded', () => {
    render(<MoneyCards money={{ summary: null, error: 'HTTP 502', drift: 0n, acceptDrift: vi.fn() }} />);
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
    expect(screen.getByText('HTTP 502')).toBeInTheDocument();
  });
});
