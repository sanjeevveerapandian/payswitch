// One payment's full history, in a panel that slides in from the right. Uses the browser's own
// <dialog>: showModal() traps keyboard focus inside it and Esc closes it, with no extra library.
import { useEffect, useRef, useState } from 'react';
import { api, errorText } from '../lib/api';
import { displayName } from '../lib/demo';
import { stateLabel, stateTone } from '../lib/live';
import { formatPaise } from '../lib/money';
import type { TxnDetails } from '../lib/types';
import { StatusBadge } from './StatusBadge';
import { IconClose } from './icons';

interface Props {
  txnId: string | null;
  onClose: () => void;
}

export function TxnDrawer({ txnId, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [details, setDetails] = useState<TxnDetails | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = dialog.current;
    if (!d) return;
    if (txnId && !d.open) d.showModal();
    if (!txnId && d.open) d.close();
  }, [txnId]);

  useEffect(() => {
    if (!txnId) return;
    let stale = false;                   // a newer txnId was opened before this answer came back
    setDetails(null);
    setError(null);
    api.txn(txnId)
      .then(d => { if (!stale) setDetails(d); })
      .catch(e => { if (!stale) setError(errorText(e)); });
    return () => { stale = true; };
  }, [txnId]);

  const start = details?.events[0] ? new Date(details.events[0].at).getTime() : 0;

  return (
    <dialog ref={dialog} className="drawer" aria-labelledby="drawer-title" onClose={onClose}
            onClick={e => { if (e.target === dialog.current) onClose(); }}>
      <div className="drawer-inner">
        <header className="drawer-head">
          <h2 id="drawer-title">Payment details</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><IconClose /></button>
        </header>

        {error && <p className="msg msg-error">{error}</p>}
        {!details && !error && <p className="muted">Loading…</p>}
        {details && (
          <>
            <div className="drawer-amount">
              <p className="drawer-big">{formatPaise(details.amount)}</p>
              <StatusBadge state={details.state} />
            </div>
            <dl className="kv">
              <dt>From</dt><dd>{displayName(details.payerVpa)} <span className="muted">{details.payerVpa} · {details.payerBank}</span></dd>
              <dt>To</dt><dd>{displayName(details.payeeVpa)} <span className="muted">{details.payeeVpa} · {details.payeeBank}</span></dd>
              <dt>Payment ID</dt><dd className="mono">{details.txnId}</dd>
            </dl>

            <h3 className="drawer-sub">Timeline</h3>
            <ol className="timeline">
              {details.events.map((e, i) => (
                <li key={i} className={`tl tl-${e.fromState === e.toState ? 'note' : stateTone(e.toState)}`}>
                  <span className="tl-dot" aria-hidden="true" />
                  <div>
                    <p className="tl-title">{e.fromState === e.toState ? 'Note' : stateLabel(e.toState)}</p>
                    <p className="tl-reason mono">{e.reason}</p>
                  </div>
                  <span className="tl-time">+{new Date(e.at).getTime() - start} ms</span>
                </li>
              ))}
            </ol>
          </>
        )}
      </div>
    </dialog>
  );
}
