// The demo's fixed cast: the six customers seeded in the three banks, and the five scenarios the
// switch can run. Kept in one place so the pay form, the feed and the tests agree.

export interface Customer {
  vpa: string;
  name: string;
  bank: string;
}

export const CUSTOMERS: Customer[] = [
  { vpa: 'ravi@banka', name: 'Ravi', bank: 'Bank A' },
  { vpa: 'meena@banka', name: 'Meena', bank: 'Bank A' },
  { vpa: 'anu@bankb', name: "Anu's shop", bank: 'Bank B' },
  { vpa: 'kiran@bankb', name: 'Kiran', bank: 'Bank B' },
  { vpa: 'kumar@bankc', name: 'Kumar', bank: 'Bank C' },
  { vpa: 'priya@bankc', name: 'Priya', bank: 'Bank C' },
];

/** "ravi@banka" -> "Ravi". Unknown addresses are shown as they are. */
export function displayName(vpa: string): string {
  return CUSTOMERS.find(c => c.vpa === vpa)?.name ?? vpa;
}

export interface Scenario {
  name: string;
  title: string;
  text: string;
  duration: string;
  tone: 'success' | 'danger' | 'warning' | 'progress';
}

export const SCENARIOS: Scenario[] = [
  { name: 'happy', title: 'Happy path', duration: '< 1 s', tone: 'success',
    text: 'Ravi pays Anu ₹200. Bank A debits, Bank B credits, SUCCESS.' },
  { name: 'insufficient-funds', title: 'Insufficient funds', duration: '< 1 s', tone: 'danger',
    text: 'Meena tries ₹1,00,000. Bank A declines, and no money moves.' },
  { name: 'debit-reply-lost', title: 'Debit reply lost', duration: '~5 s', tone: 'progress',
    text: 'Bank A debits, but its reply is lost. A status check finds the debit, and the payment goes on.' },
  { name: 'credit-unknown-deemed', title: 'Credit unknown', duration: '~15 s', tone: 'warning',
    text: 'Bank B credits but cannot confirm. DEEMED_APPROVED: never refunded on a guess. Recon settles it.' },
  { name: 'switch-crash', title: 'Switch crash', duration: '~25 s', tone: 'danger',
    text: 'The switch dies right after the debit. Docker restarts it, and the resolver finishes the payment.' },
];
