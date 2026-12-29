import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Eye, ShieldCheck } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Input } from '../../components/ui/Input';
import { IS_PREVIEW_ALLOWED, useAuth } from '../../hooks/useAuth';
import type { UserRole } from '../../types';

export function LoginPage() {
  const {
    user,
    loading: authLoading,
    login,
    signInWithGoogle,
    resetPassword,
    enterPreviewMode,
    error: authError,
  } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [resetMsg, setResetMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);

  // Redirect automatically after OAuth callback (PKCE/implicit) or active session restore
  useEffect(() => {
    if (!authLoading && user && ['customer', 'collector', 'recycler', 'admin'].includes(user.role)) {
      navigate(`/${user.role}/dashboard`, { replace: true });
    }
  }, [authLoading, user, navigate]);

  // Surface OAuth provider errors returned in URL query/hash cleanly
  useEffect(() => {
    const searchParams = new URLSearchParams(location.search);
    const hashParams = new URLSearchParams(location.hash.replace(/^#/, ''));
    const errDesc =
      searchParams.get('error_description') ||
      hashParams.get('error_description') ||
      searchParams.get('error') ||
      hashParams.get('error');
    if (errDesc) {
      setError(`Sign-in could not be completed: ${errDesc.replace(/\+/g, ' ')}`);
      window.history.replaceState({}, document.title, '/login');
    }
  }, [location.search, location.hash]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResetMsg(null);
    setLoading(true);
    try {
      const user = await login(email, password);
      navigate(`/${user.role}/dashboard`);
    } catch (err: any) {
      setError(err?.message || 'Unable to sign in. Verify that the FastAPI backend is running.');
    } finally {
      setLoading(false);
    }
  };

  const handleGoogle = async () => {
    setError(null);
    setResetMsg(null);
    setGoogleLoading(true);
    try {
      await signInWithGoogle();
    } catch (err: any) {
      setError(err?.message || 'Google OAuth failed.');
      setGoogleLoading(false);
    }
  };

  const handleReset = async () => {
    setError(null);
    setResetMsg(null);
    if (!email.trim()) {
      setError('Enter your email address first to send a password reset link.');
      return;
    }
    try {
      const msg = await resetPassword(email.trim());
      setResetMsg(msg);
    } catch (err: any) {
      setError(err?.message || 'Could not initiate password reset.');
    }
  };

  const openPreview = (role: UserRole) => {
    enterPreviewMode(role);
    navigate(`/${role}/dashboard`);
  };

  const displayedError = error || authError;

  if (authLoading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <span className="text-sm font-semibold text-eco-muted">Verifying session...</span>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-12 lg:py-16 grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
      <Card className="lg:col-span-6 space-y-6">
        <div className="space-y-1.5">
          <h1 className="text-2xl font-extrabold text-eco-dark">Sign in to EcoTrace</h1>
          <p className="text-sm text-eco-muted">
            Access your role-verified dashboard. Roles are validated server-side.
          </p>
        </div>

        {displayedError && (
          <div className="flex items-start gap-2.5 p-3.5 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-eco-danger text-sm" role="alert">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{displayedError}</span>
          </div>
        )}

        {resetMsg && (
          <div className="flex items-start gap-2.5 p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-eco-primary text-sm" role="status">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{resetMsg}</span>
          </div>
        )}

        <Button variant="outline" fullWidth onClick={handleGoogle} type="button" loading={googleLoading}>
          <svg className="w-4 h-4" viewBox="0 0 24 24" aria-hidden="true">
            <path fill="#0F7A4F" d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27 3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12c0 5.05 4.13 10 10.22 10 5.35 0 9.25-3.67 9.25-9.09 0-1.15-.15-1.81-.15-1.81Z" />
          </svg>
          Continue with Google (Supabase OAuth)
        </Button>

        <div className="relative flex items-center">
          <div className="flex-grow border-t border-eco-border" />
          <span className="mx-3 text-xs font-semibold text-eco-muted uppercase">Or email login</span>
          <div className="flex-grow border-t border-eco-border" />
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Email address"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />
          <Input
            label="Password"
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
          />
          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleReset}
              className="text-xs font-semibold text-eco-primary hover:underline"
            >
              Forgot password?
            </button>
          </div>
          <Button type="submit" fullWidth loading={loading}>
            Sign in
          </Button>
        </form>

        <p className="text-sm text-center text-eco-muted">
          New to EcoTrace?{' '}
          <Link to="/register" className="font-bold text-eco-primary hover:underline">
            Create an account
          </Link>
        </p>
      </Card>

      <div className="lg:col-span-6 space-y-5">
        {IS_PREVIEW_ALLOWED && (
          <Card className="bg-eco-dark text-white border-eco-dark space-y-4">
            <div className="inline-flex items-center gap-2 text-eco-lime text-xs font-bold uppercase tracking-wider">
              <Eye className="w-4 h-4" />
              Portfolio Preview Mode (Sample Data)
            </div>
            <h2 className="text-xl font-bold">Inspect each role dashboard offline</h2>
            <p className="text-sm text-white/75 leading-relaxed">
              Want to explore all 4 role dashboards before connecting Supabase or starting FastAPI?
              Preview mode uses clearly labeled sample data and never pretends to write to a live database.
            </p>
            <div className="grid grid-cols-2 gap-3 pt-1">
              {(['customer', 'collector', 'recycler', 'admin'] as UserRole[]).map((role) => (
                <Button
                  key={role}
                  variant={role === 'customer' ? 'lime' : 'ghost'}
                  className={role === 'customer' ? '' : 'border border-white/25 text-white hover:bg-white/10'}
                  onClick={() => openPreview(role)}
                >
                  <span className="capitalize">{role}</span>
                </Button>
              ))}
            </div>
          </Card>
        )}

        <Card padding="compact" className="flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 text-eco-primary shrink-0 mt-0.5" />
          <p className="text-xs text-eco-muted leading-relaxed">
            <strong className="text-eco-dark">Role security:</strong> In live mode, roles are stored
            in PostgreSQL and enforced on every FastAPI route plus Supabase RLS policies. Frontend
            controls never bypass authorization.
          </p>
        </Card>
      </div>
    </div>
  );
}
