// The four numbers at the top of the dashboard. The first one is the point of the whole project:
// TOTAL MONEY (customers + in transit) never changes, whatever fails.
import { formatPaise } from '../lib/money';
import type { Money } from '../hooks/useMoneySummary';
import { IconAlert, IconCheck } from './icons';

export function MoneyCards({ money }: { money: Money }) {
  const { summary, error, drift, acceptDrift } = money;
  const payments = summary ? Object.values(summary.txnsByState).reduce((a, b) => a + b, 0) : null;
  const succeeded = summary?.txnsByState.SUCCESS ?? 0;

  return (
    <div className="kpis">
      <div className={`kpi kpi-hero${drift !== 0n ? ' kpi-alarm' : ''}`}>
        <p className="kpi-label">Total money in the system</p>
        <p className="kpi-value" aria-live="polite">{summary ? formatPaise(summary.total) : error ? 'Unavailable' : '…'}</p>
        {drift === 0n ? (
          <p className="kpi-note kpi-ok"><IconCheck /> {summary ? 'Unchanged since you opened this page' : error ?? 'Loading'}</p>
        ) : (
          <div className="kpi-note kpi-bad" role="alert">
            <IconAlert /> Changed by {formatPaise(drift)}: money was created or destroyed!
            <button type="button" className="btn btn-small btn-ghost" onClick={acceptDrift}>Accept new total</button>
          </div>
        )}
      </div>
      <div className="kpi">
        <p className="kpi-label">Customer balances</p>
        <p className="kpi-value">{summary ? formatPaise(summary.customerMoney) : '…'}</p>
        <p className="kpi-note">6 customers in 3 banks</p>
      </div>
      <div className="kpi">
        <p className="kpi-label">In transit</p>
        <p className="kpi-value">{summary ? formatPaise(summary.inTransit) : '…'}</p>
        <p className="kpi-note">Debited, not yet settled</p>
      </div>
      <div className="kpi">
        <p className="kpi-label">Payments</p>
        <p className="kpi-value">{payments ?? '…'}</p>
        <p className="kpi-note">{payments ? `${succeeded} succeeded` : 'None yet'}</p>
      </div>
    </div>
  );
}
