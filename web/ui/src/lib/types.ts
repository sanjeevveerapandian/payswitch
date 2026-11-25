// The shapes of the JSON the services send. Written by hand from the real responses, so the
// compiler catches a typo like "ammount" before a user does. Money is always PAISE (whole numbers).

export type TxnState =
  | 'INITIATED' | 'DEBIT_SENT' | 'DEBITED' | 'CREDIT_SENT' | 'SUCCESS'
  | 'DEEMED_APPROVED' | 'REVERSAL_SENT' | 'REVERSED' | 'FAILED' | string;

/** GET /api/switch/admin/money-summary */
export interface MoneySummary {
  banks: BankMoney[];
  customerMoney: number;
  inTransit: number;
  total: number;
  txnsByState: Record<string, number>;
}

export interface BankMoney {
  bank: string;
  customerMoney: number;
  switchSettlement: number;
  centralReserve: number;
  inTransit: number;
  customerAccounts: number;
}

/** POST /api/psp/pay and POST /api/switch/admin/scenario/{name} */
export interface PayResult {
  txnId: string;
  state: TxnState;
  reason?: string;
  explanation?: string;      // scenarios only
}

/** One step of a payment's life. */
export interface PathStep {
  state: TxnState;
  reason: string;
  at: string;
}

/** A row of the live monitor (the SSE "snapshot" sends these). */
export interface LiveTxn {
  txnId: string;
  payerVpa: string;
  payeeVpa: string;
  amount: number;
  state: TxnState;
  createdAt: string;
  path: PathStep[];
}

/** One committed state change (the SSE "txns" event sends batches of these). */
export interface TxnEvent {
  txnId: string;
  payerVpa: string;
  payeeVpa: string;
  amount: number;
  to: TxnState;
  reason: string;
  at: string;
}

/** GET /api/switch/txns/{txnId} */
export interface TxnDetails {
  txnId: string;
  payerVpa: string;
  payeeVpa: string;
  payerBank: string;
  payeeBank: string;
  amount: number;
  state: TxnState;
  reason: string;
  events: { fromState: TxnState | null; toState: TxnState; reason: string; at: string }[];
}

/** GET/POST /api/admin/{bank}/admin/chaos */
export interface ChaosSettings {
  declineRate: number;
  errorRate: number;
  dropResponseRate: number;
  statusErrorRate: number;
  delayMs: number;
  [other: string]: number | string | null;
}

/** GET /api/admin/psp/admin/load */
export interface LoadStatus {
  running: boolean;
  requested: number;
  done: number;
  byResult: Record<string, number>;
}

/** POST /api/admin/switch/admin/recon/run */
export interface ReconResult {
  runId: number;
  status: string;
  counts: Record<string, number>;
}

/** GET /api/admin/switch/admin/settlement/last and POST .../settlement/close */
export interface Settlement {
  cycleId: number;
  status: string;
  failureReason: string | null;
  items?: unknown[];
  netPositions?: { bankCode: string; netAmount: number }[];
  grossVsNet?: { grossAmount: number; netAmountMoved: number; percentSaved: number };
}

/** POST /api/admin/switch/admin/demo/reseed */
export interface ReseedResult {
  payments: { from: string; to: string; amount: number; state: TxnState }[];
}
