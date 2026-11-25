// Admin log in, using the gateway's HTTP basic auth.
//
// The BROWSER does the log in: the first request to /api/admin/login gets 401, the browser shows its
// own user/password box, and from then on it sends the password by itself with every /api/admin/
// request until it is closed. This code never sees or stores the password; it only remembers (per
// tab, in sessionStorage) that the admin parts should be shown. Hiding them is not "logging out":
// basic auth has no log out, and the server checks the password on every admin call anyway.
import { useCallback, useEffect, useState } from 'react';

const KEY = 'payswitch.admin';

export interface Admin {
  isAdmin: boolean;
  checking: boolean;
  failed: boolean;
  login: () => Promise<void>;
  hide: () => void;
}

export function useAdmin(): Admin {
  const [isAdmin, setIsAdmin] = useState(false);
  const [checking, setChecking] = useState(false);
  const [failed, setFailed] = useState(false);

  const remember = (on: boolean) => {
    try { if (on) sessionStorage.setItem(KEY, '1'); else sessionStorage.removeItem(KEY); } catch { /* storage off */ }
  };

  const login = useCallback(async () => {
    setChecking(true);
    try {
      const res = await fetch('/api/admin/login', { cache: 'no-store' });
      setIsAdmin(res.ok);
      setFailed(!res.ok);
      remember(res.ok);
    } catch {
      setIsAdmin(false);
      setFailed(true);
    } finally {
      setChecking(false);
    }
  }, []);

  const hide = useCallback(() => { setIsAdmin(false); setFailed(false); remember(false); }, []);

  // This tab logged in before a reload: ask again (the browser re-sends the password silently).
  useEffect(() => {
    let remembered = false;
    try { remembered = sessionStorage.getItem(KEY) === '1'; } catch { /* storage off */ }
    if (remembered) login();
  }, [login]);

  return { isAdmin, checking, failed, login, hide };
}
