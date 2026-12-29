import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { LoadingSpinner } from '../components/ui/States';
import type { UserRole } from '../types';

const VALID_ROLES: ReadonlySet<UserRole> = new Set([
  'customer',
  'collector',
  'recycler',
  'admin',
]);

export function PublicRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center bg-eco-bg">
        <LoadingSpinner label="Verifying session..." />
      </div>
    );
  }

  if (user && VALID_ROLES.has(user.role)) {
    return <Navigate to={`/${user.role}/dashboard`} replace />;
  }

  return <>{children}</>;
}
