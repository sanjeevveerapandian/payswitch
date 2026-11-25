// Every call to the backend goes through here. All URLs are relative (/api/...), so the browser
// sends them to the same nginx that served this page: no CORS, and the CSP's connect-src 'self' holds.
//   public:  /api/psp/pay, /api/switch/... (an allow-list in web/nginx.conf)
//   admin:   /api/admin/{psp|switch|banka|bankb|bankc}/... (behind the gateway's admin password)
import type {
  ChaosSettings, LoadStatus, MoneySummary, PayResult, ReconResult, ReseedResult, Settlement, TxnDetails,
} from './types';

/** An error answer from a service. The services answer RFC 7807 "problem" JSON: title + detail. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly body: Record<string, unknown> | null) {
    super(message);
    this.name = 'ApiError';
  }
}

export async function request<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  let json: Record<string, unknown> | null = null;
  try { json = text ? JSON.parse(text) : null; } catch { /* not JSON, e.g. an nginx error page */ }
  if (!res.ok) {
    const message = (json?.detail as string) || (json?.title as string) || `HTTP ${res.status}`;
    throw new ApiError(message, res.status, json);
  }
  return json as T;
}

export const BANKS = [
  { code: 'banka', name: 'Bank A' },
  { code: 'bankb', name: 'Bank B' },
  { code: 'bankc', name: 'Bank C' },
] as const;
export type BankCode = (typeof BANKS)[number]['code'];

export const api = {
  // ---- public ----
  pay: (payerVpa: string, payeeVpa: string, amount: string) =>
    request<PayResult>('POST', '/api/psp/pay', { payerVpa, payeeVpa, amount }),
  moneySummary: () => request<MoneySummary>('GET', '/api/switch/admin/money-summary'),
  txn: (txnId: string) => request<TxnDetails>('GET', `/api/switch/txns/${encodeURIComponent(txnId)}`),
  scenario: (name: string) => request<PayResult>('POST', `/api/switch/admin/scenario/${encodeURIComponent(name)}`),

  // ---- admin (the browser adds the password by itself after the log in) ----
  chaos: (bank: BankCode) => request<ChaosSettings>('GET', `/api/admin/${bank}/admin/chaos`),
  setChaos: (bank: BankCode, settings: Partial<ChaosSettings>) =>
    request<ChaosSettings>('POST', `/api/admin/${bank}/admin/chaos`, settings),
  loadStatus: () => request<LoadStatus>('GET', '/api/admin/psp/admin/load'),
  startLoad: (count: number) => request<unknown>('POST', `/api/admin/psp/admin/load?count=${count}`),
  recon: (from: Date, to: Date) =>
    request<ReconResult>('POST', `/api/admin/switch/admin/recon/run?from=${from.toISOString()}&to=${to.toISOString()}`),
  closeSettlement: () => request<Settlement>('POST', '/api/admin/switch/admin/settlement/close'),
  lastSettlement: () => request<Settlement>('GET', '/api/admin/switch/admin/settlement/last'),
  reseed: () => request<ReseedResult>('POST', '/api/admin/switch/admin/demo/reseed'),
};

/** A message to show for any thrown error. */
export function errorText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
