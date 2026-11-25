// The bar above every page: its title, the theme switch, and the admin log in.
import type { Admin } from '../hooks/useAdmin';
import type { Theme } from '../hooks/useTheme';
import { IconLock, IconMoon, IconSun } from './icons';

interface Props {
  title: string;
  theme: Theme;
  onTheme: () => void;
  admin: Admin;
}

export function TopBar({ title, theme, onTheme, admin }: Props) {
  return (
    <header className="topbar">
      <h1 className="page-title">{title}</h1>
      <div className="topbar-actions">
        {admin.failed && <span className="muted small" role="status">Log in failed or cancelled</span>}
        <button type="button" className="icon-btn" onClick={onTheme}
                aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}>
          {theme === 'dark' ? <IconSun /> : <IconMoon />}
        </button>
        {admin.isAdmin ? (
          <span className="admin-on">
            <IconLock /> Admin
            <button type="button" className="link" onClick={admin.hide}>Hide</button>
          </span>
        ) : (
          <button type="button" className="btn btn-secondary btn-small" onClick={admin.login} disabled={admin.checking}>
            <IconLock /> {admin.checking ? 'Checking…' : 'Admin log in'}
          </button>
        )}
      </div>
    </header>
  );
}
