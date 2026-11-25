// Where the money is: each bank's customer money, its settlement account with the switch, and its
// reserve at the central bank. Money only moves between these boxes; the total never changes.
import type { Money } from '../hooks/useMoneySummary';
import { formatPaise } from '../lib/money';
import { Card } from '../components/Card';
import { MoneyCards } from '../components/MoneyCards';
import { StatusBadge } from '../components/StatusBadge';
import { SettlementView } from './admin/SettlementView';

const BANK_NAMES: Record<string, string> = { BANKA: 'Bank A', BANKB: 'Bank B', BANKC: 'Bank C' };

export function Ledger({ money, isAdmin }: { money: Money; isAdmin: boolean }) {
  const s = money.summary;
  return (
    <div className="stack">
      <MoneyCards money={money} />
      <Card title="Where the money is"
            subtitle="Customer money at each bank, and what each bank owes or is owed through the switch.">
        {!s ? <p className="muted">{money.error ?? 'Loading…'}</p> : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Bank</th>
                  <th scope="col" className="num">Customers</th>
                  <th scope="col" className="num">Settlement account</th>
                  <th scope="col" className="num">Central reserve</th>
                </tr>
              </thead>
              <tbody>
                {s.banks.map(b => (
                  <tr key={b.bank}>
                    <th scope="row">{BANK_NAMES[b.bank] ?? b.bank}</th>
                    <td className="num">{formatPaise(b.customerMoney)}</td>
                    <td className="num">{formatPaise(b.switchSettlement)}</td>
                    <td className="num">{formatPaise(b.centralReserve)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <Card title="Payments by state">
        {s && Object.keys(s.txnsByState).length > 0 ? (
          <ul className="state-counts">
            {Object.entries(s.txnsByState).map(([state, n]) => (
              <li key={state}><StatusBadge state={state} /> <strong>{n}</strong></li>
            ))}
          </ul>
        ) : <p className="muted">No payments yet.</p>}
      </Card>
      {isAdmin && <SettlementView />}
    </div>
  );
}
