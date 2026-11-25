// The live monitor's connection: one EventSource (Server-Sent Events) to the switch, for the whole app.
import { useEffect, useMemo, useState } from 'react';
import { applyEvents, fromSnapshot, newestFirst, type Rows } from '../lib/live';
import type { LiveTxn, TxnEvent } from '../lib/types';

export interface Live {
  txns: LiveTxn[];              // newest first, at most 50
  byId: Rows;
  connected: boolean;
}

export function useLiveTxns(url = '/api/switch/events/txns'): Live {
  const [rows, setRows] = useState<Rows>(() => new Map());
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    // EventSource reconnects by itself when the connection drops (the switch-crash scenario kills
    // the switch for a few seconds), and the server sends a fresh snapshot on every new connection.
    const source = new EventSource(url);
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);
    source.addEventListener('snapshot', ev => {
      setRows(fromSnapshot(JSON.parse((ev as MessageEvent).data) as LiveTxn[]));
    });
    source.addEventListener('txns', ev => {
      const batch = JSON.parse((ev as MessageEvent).data) as TxnEvent[];
      setRows(old => applyEvents(old, batch));       // the function form: always the latest rows
    });
    return () => source.close();                      // leaving the page closes the connection
  }, [url]);

  const txns = useMemo(() => newestFirst(rows), [rows]);
  return { txns, byId: rows, connected };
}
