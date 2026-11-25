// Money on screen. The services send PAISE as whole numbers; this file turns them into "₹1,23,456.78".
// BigInt keeps it exact: a paise amount is never turned into a floating-point number of rupees.

/** 12345678 paise -> "₹1,23,456.78" (Indian digit grouping). null/undefined -> "–". */
export function formatPaise(paise: number | bigint | null | undefined): string {
  if (paise === null || paise === undefined) return '–';
  let p = BigInt(paise);
  const sign = p < 0n ? '-' : '';
  if (p < 0n) p = -p;
  const rupees = (p / 100n).toLocaleString('en-IN');
  const rest = String(p % 100n).padStart(2, '0');
  return `${sign}₹${rupees}.${rest}`;
}

/** The same amount without the paise when they are zero: "₹200" instead of "₹200.00". */
export function formatPaiseShort(paise: number | bigint): string {
  const full = formatPaise(paise);
  return full.endsWith('.00') ? full.slice(0, -3) : full;
}

export const MAX_RUPEES = 100000;

/**
 * Checks what the user typed in the amount box, BEFORE sending it. Returns an error message, or
 * null if it is fine. The PSP checks again (the browser is never trusted); this is only so the user
 * sees the problem at once. The amount is sent as the typed text ("200.50"), never as a number.
 */
export function amountError(text: string): string | null {
  const t = text.trim();
  if (t === '') return 'Enter an amount.';
  if (!/^\d{1,6}(\.\d{1,2})?$/.test(t)) return 'Use rupees with at most two decimals, like 200 or 200.50.';
  const [whole, frac = ''] = t.split('.');
  const paise = BigInt(whole) * 100n + BigInt(frac.padEnd(2, '0'));
  if (paise === 0n) return 'The amount must be more than zero.';
  if (paise > BigInt(MAX_RUPEES) * 100n) return 'The most you can pay is ₹1,00,000.';
  return null;
}
