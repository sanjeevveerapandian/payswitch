// The states one payment went through, left to right: INITIATED > DEBIT_SENT > DEBITED > ...
// It shows the REAL path (from the switch's event log), not a fixed diagram, so a failure path like
// DEBITED > CREDIT_SENT > DEEMED_APPROVED shows up exactly as it happened.
import { stateLabel, stateTone } from '../lib/live';
import type { PathStep } from '../lib/types';

export function PaymentPath({ path, compact = false }: { path: PathStep[]; compact?: boolean }) {
  if (path.length === 0) return null;
  return (
    <ol className={`path${compact ? ' path-compact' : ''}`} aria-label="Payment steps">
      {path.map((step, i) => (
        <li key={step.state} className={`path-step path-${stateTone(step.state)}`} title={step.reason}>
          <span className="path-dot" aria-hidden="true" />
          <span className="path-label">{stateLabel(step.state)}</span>
          {i < path.length - 1 && <span className="path-line" aria-hidden="true" />}
        </li>
      ))}
    </ol>
  );
}
