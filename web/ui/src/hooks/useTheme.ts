// Light or dark. Starts from the visitor's system setting; the toggle's choice is remembered in this
// browser only (localStorage). The colours themselves live in styles.css, keyed on data-theme.
import { useEffect, useState } from 'react';

export type Theme = 'light' | 'dark';
const KEY = 'payswitch.theme';

function initial(): Theme {
  try {
    const saved = localStorage.getItem(KEY);
    if (saved === 'light' || saved === 'dark') return saved;
  } catch { /* storage off */ }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(initial);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  const toggle = () => setTheme(old => {
    const next = old === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(KEY, next); } catch { /* storage off */ }
    return next;
  });
  return [theme, toggle];
}
