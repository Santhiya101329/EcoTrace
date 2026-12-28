import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, getStoredToken, setStoredToken } from '../services/api';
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

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshProfile = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await apiRequest<UserProfile>('/me');
      setUser(profile);
      setIsPreviewMode(false);
    } catch {
      setStoredToken(null);
      setUser(null);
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

    if (isSupabaseConfigured && supabase) {
      supabase.auth.getSession().then(({ data }) => {
        if (data.session?.access_token) {
          setStoredToken(data.session.access_token);
        }
        refreshProfile();
      });
      const { data: sub } = supabase.auth.onAuthStateChange((_evt, session) => {
        if (session?.access_token) {
          setStoredToken(session.access_token);
          refreshProfile();
        }
      });
      return () => sub.subscription.unsubscribe();
    }

    refreshProfile();

    const onUnauthorized = () => {
      setUser(null);
      setIsPreviewMode(false);
      setError('Your session expired. Please sign in again.');
    };
    window.addEventListener('ecotrace:unauthorized', onUnauthorized);
    return () => window.removeEventListener('ecotrace:unauthorized', onUnauthorized);
  }, [refreshProfile]);

  const login = async (email: string, password: string): Promise<UserProfile> => {
    setError(null);
    sessionStorage.removeItem('ecotrace_preview_role');
    if (isSupabaseConfigured && supabase) {
      const { data, error: sbError } = await supabase.auth.signInWithPassword({ email, password });
      if (!sbError && data.session?.access_token) {
        setStoredToken(data.session.access_token);
        const profile = await apiRequest<UserProfile>('/me');
        setUser(profile);
        setIsPreviewMode(false);
        return profile;
      }
      // Fall through to FastAPI local auth only if Supabase isn't holding this user
      if (sbError) {
        throw new Error(sbError.message);
      }
    }
    const res = await apiRequest<{ access_token: string; user: UserProfile }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    setUser(res.user);
    setIsPreviewMode(false);
    return res.user;
  };

  const register = async (payload: Record<string, unknown>): Promise<UserProfile> => {
    setError(null);
    sessionStorage.removeItem('ecotrace_preview_role');
    if (isSupabaseConfigured && supabase && payload.requested_role === 'customer') {
      const { data, error: sbError } = await supabase.auth.signUp({
        email: String(payload.email || ''),
        password: String(payload.password || ''),
        options: {
          data: { full_name: String(payload.full_name || '') },
        },
      });
      if (sbError) {
        throw new Error(sbError.message);
      }
      if (data.session?.access_token) {
        setStoredToken(data.session.access_token);
        const profile = await apiRequest<UserProfile>('/me');
        setUser(profile);
        setIsPreviewMode(false);
        return profile;
      }
      throw new Error('Registration successful! Please check your email to verify your account before signing in.');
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
