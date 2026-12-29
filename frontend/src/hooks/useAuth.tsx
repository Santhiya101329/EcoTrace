import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { ApiError, apiRequest, getStoredToken, setStoredToken } from '../services/api';
import { isSupabaseConfigured, supabase } from '../services/supabase';
import type { UserProfile, UserRole } from '../types';

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  isPreviewMode: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<UserProfile>;
  register: (payload: Record<string, unknown>) => Promise<UserProfile>;
  signInWithGoogle: () => Promise<void>;
  resetPassword: (email: string) => Promise<string>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  enterPreviewMode: (role: UserRole) => void;
  exitPreviewMode: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const PREVIEW_USERS: Record<UserRole, UserProfile> = {
  customer: {
    id: 'preview-customer',
    email: 'customer.preview@ecotrace.local',
    full_name: 'Ananya S. (Sample Preview)',
    phone: '+91 98000 00005',
    role: 'customer',
    is_active: true,
    is_approved: true,
    preferred_language: 'en',
  },
  collector: {
    id: 'preview-collector',
    email: 'collector.preview@ecotrace.local',
    full_name: 'Arjun K. (Sample Preview)',
    phone: '+91 98000 00002',
    role: 'collector',
    is_active: true,
    is_approved: true,
    preferred_language: 'en',
  },
  recycler: {
    id: 'preview-recycler',
    email: 'recycler.preview@ecotrace.local',
    full_name: 'GreenLoop Ops (Sample Preview)',
    phone: '+91 98000 00004',
    role: 'recycler',
    is_active: true,
    is_approved: true,
    preferred_language: 'en',
  },
  admin: {
    id: 'preview-admin',
    email: 'admin.preview@ecotrace.local',
    full_name: 'Priya N. (Sample Preview)',
    phone: '+91 98000 00001',
    role: 'admin',
    is_active: true,
    is_approved: true,
    preferred_language: 'en',
  },
};

export const IS_PREVIEW_ALLOWED =
  !import.meta.env.PROD && import.meta.env.VITE_APP_ENV !== 'production';

const VALID_USER_ROLES: ReadonlySet<UserRole> = new Set([
  'customer',
  'collector',
  'recycler',
  'admin',
]);

function isValidUserProfile(profile: unknown): profile is UserProfile {
  if (!profile || typeof profile !== 'object') return false;
  const candidate = profile as Partial<UserProfile>;
  return (
    typeof candidate.id === 'string' &&
    candidate.id.length > 0 &&
    typeof candidate.role === 'string' &&
    VALID_USER_ROLES.has(candidate.role as UserRole)
  );
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const manualAuthInFlightRef = useRef(false);

  const refreshProfile = useCallback(async (fromSupabaseSession = false) => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await apiRequest<UserProfile>('/me');
      if (!isValidUserProfile(profile)) {
        throw new ApiError('Verified user role is missing or invalid.', 401);
      }
      setUser(profile);
      setIsPreviewMode(false);
      setError(null);
    } catch (err: any) {
      const isAuthFailure = err instanceof ApiError && (err.status === 401 || err.status === 403);
      if (isAuthFailure) {
        setStoredToken(null);
        sessionStorage.removeItem('ecotrace_preview_role');
      }
      setUser(null);
      if (fromSupabaseSession && isSupabaseConfigured && supabase && isAuthFailure) {
        await supabase.auth.signOut().catch(() => undefined);
        setError(err.message || 'Authentication token rejected by server.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const previewRole = sessionStorage.getItem('ecotrace_preview_role') as UserRole | null;
    if (!IS_PREVIEW_ALLOWED && previewRole) {
      sessionStorage.removeItem('ecotrace_preview_role');
    } else if (IS_PREVIEW_ALLOWED && previewRole && PREVIEW_USERS[previewRole] && !getStoredToken()) {
      setUser(PREVIEW_USERS[previewRole]);
      setIsPreviewMode(true);
      setLoading(false);
      return;
    }

    const onUnauthorized = () => {
      setUser(null);
      setIsPreviewMode(false);
      setError('Your session expired. Please sign in again.');
    };
    window.addEventListener('ecotrace:unauthorized', onUnauthorized);

    let unsubscribe: (() => void) | undefined;
    if (isSupabaseConfigured && supabase) {
      supabase.auth.getSession().then(({ data }) => {
        if (data.session?.access_token) {
          setStoredToken(data.session.access_token);
          refreshProfile(true);
        } else {
          refreshProfile(false);
        }
      });
      const { data: sub } = supabase.auth.onAuthStateChange((event, session) => {
        if (event === 'SIGNED_OUT') {
          setStoredToken(null);
          setUser(null);
          setIsPreviewMode(false);
          setLoading(false);
          return;
        }
        if (session?.access_token) {
          setStoredToken(session.access_token);
          if (event === 'TOKEN_REFRESHED' || manualAuthInFlightRef.current) {
            return;
          }
          refreshProfile(true);
        }
      });
      unsubscribe = () => sub.subscription.unsubscribe();
    } else {
      refreshProfile(false);
    }

    return () => {
      window.removeEventListener('ecotrace:unauthorized', onUnauthorized);
      unsubscribe?.();
    };
  }, [refreshProfile]);

  const login = async (email: string, password: string): Promise<UserProfile> => {
    setError(null);
    sessionStorage.removeItem('ecotrace_preview_role');
    let supabaseAuthError: string | null = null;

    if (isSupabaseConfigured && supabase) {
      manualAuthInFlightRef.current = true;
      try {
        const { data, error: sbError } = await supabase.auth.signInWithPassword({ email, password });
        if (!sbError && data.session?.access_token) {
          setStoredToken(data.session.access_token);
          try {
            const profile = await apiRequest<UserProfile>('/me');
            if (!isValidUserProfile(profile)) {
              throw new ApiError('Verified user role is missing or invalid.', 401);
            }
            setUser(profile);
            setIsPreviewMode(false);
            return profile;
          } catch (meErr: any) {
            setStoredToken(null);
            await supabase.auth.signOut().catch(() => undefined);
            throw meErr;
          }
        }
        if (sbError) {
          supabaseAuthError = sbError.message;
        }
      } finally {
        manualAuthInFlightRef.current = false;
      }
    }

    // Fall through to FastAPI local auth (supports Collector, Admin, Recycler, and DB-only accounts)
    try {
      const res = await apiRequest<{ access_token: string; user: UserProfile }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      setStoredToken(res.access_token);
      const verifiedProfile = await apiRequest<UserProfile>('/me');
      if (!isValidUserProfile(verifiedProfile)) {
        setStoredToken(null);
        throw new ApiError('Verified user role is missing or invalid.', 401);
      }
      setUser(verifiedProfile);
      setIsPreviewMode(false);
      return verifiedProfile;
    } catch (apiErr: any) {
      if (supabaseAuthError && supabaseAuthError.toLowerCase().includes('email not confirmed')) {
        throw new Error(supabaseAuthError);
      }
      throw apiErr;
    }
  };

  const register = async (payload: Record<string, unknown>): Promise<UserProfile> => {
    setError(null);
    sessionStorage.removeItem('ecotrace_preview_role');
    if (isSupabaseConfigured && supabase && payload.requested_role === 'customer') {
      manualAuthInFlightRef.current = true;
      try {
        const { data, error: sbError } = await supabase.auth.signUp({
          email: String(payload.email || ''),
          password: String(payload.password || ''),
          options: {
            data: {
              full_name: String(payload.full_name || ''),
              phone: payload.phone ? String(payload.phone) : undefined,
              city: payload.city ? String(payload.city) : payload.service_city ? String(payload.service_city) : undefined,
            },
          },
        });
        if (sbError) {
          throw new Error(sbError.message);
        }
        if (data.session?.access_token) {
          setStoredToken(data.session.access_token);
          try {
            const profile = await apiRequest<UserProfile>('/me');
            if (!isValidUserProfile(profile)) {
              throw new ApiError('Verified user role is missing or invalid.', 401);
            }
            setUser(profile);
            setIsPreviewMode(false);
            return profile;
          } catch (meErr: any) {
            setStoredToken(null);
            await supabase.auth.signOut().catch(() => undefined);
            throw meErr;
          }
        }
        throw new Error('Registration successful! Please check your email to verify your account before signing in.');
      } finally {
        manualAuthInFlightRef.current = false;
      }
    }
    const res = await apiRequest<{ access_token: string; user: UserProfile }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setStoredToken(res.access_token);
    setUser(res.user);
    setIsPreviewMode(false);
    return res.user;
  };

  const resetPassword = async (email: string): Promise<string> => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error('Password reset emails require Supabase Auth configuration.');
    }
    const { error: resetErr } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/login`,
    });
    if (resetErr) throw new Error(resetErr.message);
    return 'Password reset link sent to your email address.';
  };

  const signInWithGoogle = async () => {
    setError(null);
    if (!isSupabaseConfigured || !supabase) {
      throw new Error(
        'Google OAuth requires Supabase configuration (VITE_SUPABASE_URL & VITE_SUPABASE_ANON_KEY). Use email sign-in or Sample Preview mode locally.'
      );
    }
    const { error: oauthError } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: { redirectTo: `${window.location.origin}/login` },
    });
    if (oauthError) {
      throw new Error(oauthError.message);
    }
  };

  const logout = async () => {
    sessionStorage.removeItem('ecotrace_preview_role');
    setStoredToken(null);
    if (isSupabaseConfigured && supabase) {
      await supabase.auth.signOut().catch(() => undefined);
    }
    setUser(null);
    setIsPreviewMode(false);
  };

  const enterPreviewMode = (role: UserRole) => {
    if (!IS_PREVIEW_ALLOWED) return;
    setStoredToken(null);
    sessionStorage.setItem('ecotrace_preview_role', role);
    setUser(PREVIEW_USERS[role]);
    setIsPreviewMode(true);
  };

  const exitPreviewMode = () => {
    sessionStorage.removeItem('ecotrace_preview_role');
    setUser(null);
    setIsPreviewMode(false);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isPreviewMode,
        error,
        login,
        register,
        signInWithGoogle,
        resetPassword,
        logout,
        refreshProfile,
        enterPreviewMode,
        exitPreviewMode,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
