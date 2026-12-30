import { Link, useLocation } from 'react-router-dom';
import { LogOut, Menu, X } from 'lucide-react';
import { useState } from 'react';
import { EcoTraceLogo } from '../ui/EcoTraceLogo';
import { Button } from '../ui/Button';
import { useAuth } from '../../hooks/useAuth';

export function Navbar() {
  const { user, logout, isPreviewMode } = useAuth();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const isHome = location.pathname === '/overview';

  const dashPath = user ? `/${user.role}/dashboard` : '/login';

  return (
    <header
      className={`sticky top-0 z-40 border-b ${
        isHome
          ? 'bg-eco-dark border-white/10 text-white'
          : 'bg-white/95 backdrop-blur border-eco-border text-eco-dark'
      }`}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between gap-4">
        <Link to="/" aria-label="EcoTrace Home">
          <EcoTraceLogo inverted={isHome} />
        </Link>

        <nav className="hidden md:flex items-center gap-8 text-sm font-semibold" aria-label="Primary navigation">
          <Link
            to="/overview"
            className={isHome ? 'text-white/85 hover:text-eco-lime transition-colors' : 'text-eco-muted hover:text-eco-primary transition-colors'}
          >
            How it works
          </Link>
          <Link
            to="/for-business"
            className={isHome ? 'text-white/85 hover:text-eco-lime transition-colors' : 'text-eco-muted hover:text-eco-primary transition-colors'}
          >
            For business
          </Link>
          <Link
            to="/track"
            className={isHome ? 'text-white/85 hover:text-eco-lime transition-colors' : 'text-eco-muted hover:text-eco-primary transition-colors'}
          >
            Track item
          </Link>
          <Link
            to="/help"
            className={isHome ? 'text-white/85 hover:text-eco-lime transition-colors' : 'text-eco-muted hover:text-eco-primary transition-colors'}
          >
            Help
          </Link>
        </nav>

        <div className="hidden md:flex items-center gap-3">
          {user ? (
            <>
              <Link to={dashPath}>
                <Button variant={isHome ? 'lime' : 'primary'} size="sm">
                  {isPreviewMode ? `${user.role.toUpperCase()} Preview` : 'Dashboard'}
                </Button>
              </Link>
              <Button
                variant={isHome ? 'ghost' : 'outline'}
                size="sm"
                className={isHome ? 'text-white hover:bg-white/10' : ''}
                onClick={logout}
              >
                <LogOut className="w-4 h-4" />
                Sign out
              </Button>
            </>
          ) : (
            <Link to="/login">
              <Button variant={isHome ? 'lime' : 'primary'} size="sm">
                <svg className="w-4 h-4" viewBox="0 0 24 24" aria-hidden="true">
                  <path fill="currentColor" d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27 3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12c0 5.05 4.13 10 10.22 10 5.35 0 9.25-3.67 9.25-9.09 0-1.15-.15-1.81-.15-1.81Z" />
                </svg>
                Sign in with Google
              </Button>
            </Link>
          )}
        </div>

        <button
          type="button"
          className={`md:hidden shrink-0 inline-flex items-center justify-center p-2 rounded-[12px] border transition-colors ${
            isHome
              ? 'text-white border-white/20 hover:bg-white/10'
              : 'text-eco-dark border-eco-border bg-white hover:bg-eco-bg'
          }`}
          onClick={() => setOpen((v) => !v)}
          aria-label="Toggle navigation menu"
          aria-expanded={open}
        >
          {open ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </div>

      {open && (
        <div
          className={`md:hidden border-t px-4 py-4 space-y-3 ${
            isHome ? 'bg-eco-dark border-white/10 text-white' : 'bg-white border-eco-border text-eco-dark'
          }`}
        >
          <Link to="/overview" onClick={() => setOpen(false)} className="block py-2 font-semibold">
            How it works
          </Link>
          <Link to="/for-business" onClick={() => setOpen(false)} className="block py-2 font-semibold">
            For business
          </Link>
          <Link to="/track" onClick={() => setOpen(false)} className="block py-2 font-semibold">
            Track item
          </Link>
          <Link to="/help" onClick={() => setOpen(false)} className="block py-2 font-semibold">
            Help
          </Link>
          <Link to={user ? dashPath : '/login'} onClick={() => setOpen(false)} className="block pt-2">
            <Button variant={isHome ? 'lime' : 'primary'} fullWidth>
              {user ? (isPreviewMode ? `${user.role.toUpperCase()} Preview` : 'Open Dashboard') : 'Sign in'}
            </Button>
          </Link>
          {user && (
            <Button
              variant={isHome ? 'ghost' : 'outline'}
              fullWidth
              className={isHome ? 'text-white border-white/20 hover:bg-white/10' : ''}
              onClick={() => {
                setOpen(false);
                logout();
              }}
            >
              <LogOut className="w-4 h-4" />
              Sign out
            </Button>
          )}
        </div>
      )}
    </header>
  );
}
