// The landing page: what this is, the money numbers, the pay form and the live list.
import type { Money } from '../hooks/useMoneySummary';
import type { Live } from '../hooks/useLiveTxns';
import { Intro } from '../components/Intro';
import { LiveFeed } from '../components/LiveFeed';
import { MoneyCards } from '../components/MoneyCards';
import { PayForm } from '../components/PayForm';

export function Overview({ money, live, onOpen }: { money: Money; live: Live; onOpen: (txnId: string) => void }) {
  return (
    <div className="stack">
      <Intro />
      <MoneyCards money={money} />
      <div className="grid-pay">
        <PayForm live={live.byId} onOpen={onOpen} />
        <LiveFeed txns={live.txns} connected={live.connected} onOpen={onOpen} limit={8} />
      </div>
    </div>
  );
}
