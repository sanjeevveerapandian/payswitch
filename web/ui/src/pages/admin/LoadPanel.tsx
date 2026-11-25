// Bulk load: the PSP sends 1,000 payments between the demo customers. The progress is asked for
// once a second while it runs. A second start while one runs gets 409, which just means "watch it".
import { useCallback, useEffect, useState } from 'react';
import { ApiError, api, errorText } from '../../lib/api';
import type { LoadStatus } from '../../lib/types';
import { Card } from '../../components/Card';
import { StatusBadge } from '../../components/StatusBadge';

export function LoadPanel() {
  const [status, setStatus] = useState<LoadStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setStatus(await api.loadStatus());
      setError(null);
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  // Poll only while a run is going.
  useEffect(() => {
    if (!status?.running) return;
    const timer = setInterval(refresh, 1000);
    return () => clearInterval(timer);
  }, [status?.running, refresh]);

  async function start() {
    try {
      await api.startLoad(1000);
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 409)) { setError(errorText(e)); return; }
    }
    refresh();
  }

  return (
    <Card title="Load" subtitle="1,000 payments between the demo customers, sent by the PSP.">
      <div className="row">
        <button type="button" className="btn btn-primary" onClick={start} disabled={status?.running}>
          {status?.running ? 'Running…' : 'Run 1,000 payments'}
        </button>
        {status && status.requested > 0 && (
          <span className="muted" aria-live="polite">
            {status.done} / {status.requested} done{status.running ? '' : ' (finished)'}
          </span>
        )}
      </div>
      {status && status.requested > 0 && (
        <progress className="progress" max={Math.max(1, status.requested)} value={status.done} aria-label="Load progress" />
      )}
      {status && Object.keys(status.byResult).length > 0 && (
        <ul className="state-counts">
          {Object.entries(status.byResult).map(([r, n]) => <li key={r}><StatusBadge state={r} /> <strong>{n}</strong></li>)}
        </ul>
      )}
      {error && <p className="msg msg-error">{error}</p>}
    </Card>
  );
}
