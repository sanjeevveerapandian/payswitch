// The last settlement cycle: how much each bank pays in or receives (net), and how much moving less
// money saved compared with settling every payment on its own (gross). Admin only.
import { useCallback, useEffect, useState } from 'react';
import { ApiError, api, errorText } from '../../lib/api';
import { formatPaise } from '../../lib/money';
import type { Settlement } from '../../lib/types';
import { Card } from '../../components/Card';
import { StatusBadge } from '../../components/StatusBadge';

export function SettlementView({ refreshKey = 0 }: { refreshKey?: number }) {
  const [last, setLast] = useState<Settlement | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setLast(await api.lastSettlement());
      setError(null);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setLast(null);    // nothing settled yet
      else setError(errorText(e));
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshKey]);

  const g = last?.grossVsNet;
  return (
    <Card title="Last settlement" subtitle="Banks settle the NET amount once per cycle, not every payment.">
      {error && <p className="msg msg-error">{error}</p>}
      {!error && !last && <p className="muted">Nothing settled yet.</p>}
      {last && (
        <>
          <p className="settle-line">
            Cycle {last.cycleId} <StatusBadge state={last.status === 'SETTLED' ? 'SUCCESS' : last.status} />{' '}
            {last.items?.length ?? 0} payments · gross {formatPaise(g?.grossAmount ?? 0)} · net moved{' '}
            {formatPaise(g?.netAmountMoved ?? 0)} ({g?.percentSaved ?? 0}% less)
          </p>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th scope="col">Bank</th><th scope="col" className="num">Net position</th><th scope="col">Meaning</th></tr></thead>
              <tbody>
                {(last.netPositions ?? []).map(p => (
                  <tr key={p.bankCode}>
                    <th scope="row">{p.bankCode}</th>
                    <td className="num">{formatPaise(p.netAmount)}</td>
                    <td>{p.netAmount > 0 ? 'Receives' : p.netAmount < 0 ? 'Pays in' : 'Nothing to move'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Card>
  );
}
