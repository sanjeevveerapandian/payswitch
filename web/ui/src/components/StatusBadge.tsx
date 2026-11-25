// A payment state as a coloured pill: green SUCCESS, red FAILED, amber DEEMED_APPROVED, blue while
// it is still moving. The text is always there too, so colour is never the only signal.
import { stateLabel, stateTone } from '../lib/live';

export function StatusBadge({ state }: { state: string }) {
  return <span className={`badge badge-${stateTone(state)}`}>{stateLabel(state)}</span>;
}
