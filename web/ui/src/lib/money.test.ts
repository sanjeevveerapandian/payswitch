import { describe, expect, it } from 'vitest';
import { amountError, formatPaise, formatPaiseShort } from './money';

describe('formatPaise', () => {
  it('shows rupees and paise with Indian digit grouping', () => {
    expect(formatPaise(20000)).toBe('₹200.00');
    expect(formatPaise(1750000)).toBe('₹17,500.00');
    expect(formatPaise(12345678)).toBe('₹1,23,456.78');
    expect(formatPaise(5)).toBe('₹0.05');
  });

  it('keeps the sign of a negative amount (a settlement account can be negative)', () => {
    expect(formatPaise(-100)).toBe('-₹1.00');
  });

  it('is exact for amounts far beyond what a double can hold to the paisa', () => {
    expect(formatPaise(123456789012345678n)).toBe('₹1,23,45,67,89,01,23,456.78');
  });

  it('shows a dash for a missing amount', () => {
    expect(formatPaise(null)).toBe('–');
    expect(formatPaise(undefined)).toBe('–');
  });

  it('drops .00 in the short form only', () => {
    expect(formatPaiseShort(20000)).toBe('₹200');
    expect(formatPaiseShort(20050)).toBe('₹200.50');
  });
});

describe('amountError', () => {
  it('accepts whole rupees and up to two decimals', () => {
    expect(amountError('200')).toBeNull();
    expect(amountError(' 200.5 ')).toBeNull();
    expect(amountError('100000.00')).toBeNull();
    expect(amountError('0.01')).toBeNull();
  });

  it('refuses what the PSP would refuse', () => {
    expect(amountError('')).toMatch(/enter an amount/i);
    expect(amountError('1.001')).toMatch(/two decimals/);
    expect(amountError('-5')).toMatch(/two decimals/);
    expect(amountError('1e3')).toMatch(/two decimals/);
    expect(amountError('0')).toMatch(/more than zero/);
    expect(amountError('0.00')).toMatch(/more than zero/);
    expect(amountError('100000.01')).toMatch(/1,00,000/);
  });
});
