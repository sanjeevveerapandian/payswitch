// TOTAL MONEY, asked for once a second. The first total seen is the baseline: if the total ever
// differs from it, money was created or destroyed, which must never happen, so the UI raises an alarm.
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, errorText } from '../lib/api';
import type { MoneySummary } from '../lib/types';

export interface Money {
  summary: MoneySummary | null;
  error: string | null;
  /** total - baseline, in paise. 0 = the invariant holds. */
  drift: bigint;
  acceptDrift: () => void;
}

export function useMoneySummary(intervalMs = 1000): Money {
  const [summary, setSummary] = useState<MoneySummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const baseline = useRef<bigint | null>(null);     // a ref: changing it alone needs no re-render
  const [drift, setDrift] = useState(0n);

  useEffect(() => {
    let stopped = false;
    async function poll() {
      try {
        const m = await api.moneySummary();
        if (stopped) return;
        const total = BigInt(m.total);
        if (baseline.current === null) baseline.current = total;
        setDrift(total - baseline.current);
        setSummary(m);
        setError(null);
      } catch (e) {
        if (!stopped) setError(errorText(e));
      }
    }
    poll();
    const timer = setInterval(poll, intervalMs);
    return () => { stopped = true; clearInterval(timer); };
  }, [intervalMs]);

  const acceptDrift = useCallback(() => {
    if (summary) baseline.current = BigInt(summary.total);
    setDrift(0n);
  }, [summary]);

  return { summary, error, drift, acceptDrift };
}
