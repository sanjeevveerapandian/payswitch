// Make each bank unreliable on purpose. A slider change is sent 300 ms after the slider stops (not on
// every pixel), and the bank switches chaos off by itself 5 minutes after the last change.
import { useEffect, useRef, useState } from 'react';
import { BANKS, api, errorText, type BankCode } from '../../lib/api';
import type { ChaosSettings } from '../../lib/types';
import { Card } from '../../components/Card';

const KNOBS = [
  { key: 'declineRate', label: 'Decline', kind: 'rate' },
  { key: 'errorRate', label: 'HTTP 500', kind: 'rate' },
  { key: 'dropResponseRate', label: 'Drop reply', kind: 'rate' },
  { key: 'statusErrorRate', label: 'Status check error', kind: 'rate' },
  { key: 'delayMs', label: 'Delay', kind: 'ms' },
] as const;

function show(kind: 'rate' | 'ms', value: number): string {
  return kind === 'rate' ? `${Math.round(value * 100)}%` : `${value} ms`;
}

export function ChaosPanel() {
  const [settings, setSettings] = useState<Partial<Record<BankCode, ChaosSettings>>>({});
  const [error, setError] = useState<string | null>(null);
  const timers = useRef<Partial<Record<BankCode, ReturnType<typeof setTimeout>>>>({});

  async function load() {
    try {
      const all = await Promise.all(BANKS.map(b => api.chaos(b.code)));
      setSettings(Object.fromEntries(BANKS.map((b, i) => [b.code, all[i]])));
      setError(null);
    } catch (e) {
      setError(errorText(e));
    }
  }

  useEffect(() => { load(); }, []);

  function change(bank: BankCode, key: string, value: number) {
    const next = { ...settings[bank]!, [key]: value };
    setSettings(old => ({ ...old, [bank]: next }));
    clearTimeout(timers.current[bank]);
    timers.current[bank] = setTimeout(() => {
      api.setChaos(bank, next).catch(e => setError(errorText(e)));
    }, 300);
  }

  async function resetAll() {
    await Promise.all(BANKS.map(b => api.setChaos(b.code, {}).catch(() => null)));
    await load();
  }

  return (
    <Card title="Chaos" subtitle="Make a bank unreliable for every payment. Switches itself off 5 minutes after the last change."
          action={<button type="button" className="btn btn-secondary btn-small" onClick={resetAll}>Reset all</button>}>
      {error && <p className="msg msg-error">{error}</p>}
      <div className="chaos">
        {BANKS.map(b => {
          const s = settings[b.code];
          return (
            <div key={b.code} className="chaos-bank">
              <h3>{b.name}</h3>
              {!s ? <p className="muted">Loading…</p> : KNOBS.map(k => {
                const id = `${b.code}-${k.key}`;
                const value = Number(s[k.key] ?? 0);
                return (
                  <div key={k.key} className="slider">
                    <label htmlFor={id}>{k.label}</label>
                    <output htmlFor={id}>{show(k.kind, value)}</output>
                    <input id={id} type="range" min={0} max={k.kind === 'rate' ? 1 : 2000}
                           step={k.kind === 'rate' ? 0.01 : 50} value={value}
                           onChange={e => change(b.code, k.key, k.kind === 'rate' ? Number(e.target.value) : parseInt(e.target.value, 10))} />
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>
    </Card>
  );
}
