import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthProvider } from '../hooks/useAuth';
import { PublicRoute } from '../routes/PublicRoute';
import { ProtectedRoute } from '../routes/ProtectedRoute';
import { LoginPage } from '../pages/public/LoginPage';
import { setStoredToken } from '../services/api';

function TestAppRouter({ initialEntries }: { initialEntries: string[] }) {
  return (
    <AuthProvider>
      <MemoryRouter initialEntries={initialEntries}>
        <Routes>
          <Route
            path="/"
            element={
              <PublicRoute>
                <LoginPage />
              </PublicRoute>
            }
          />
          <Route
            path="/login"
            element={
              <PublicRoute>
                <LoginPage />
              </PublicRoute>
            }
          />
          <Route
            path="/customer/dashboard"
            element={
              <ProtectedRoute allowedRoles={['customer']}>
                <div>Customer Dashboard View</div>
              </ProtectedRoute>
            }
          />
          <Route
            path="/collector/dashboard"
            element={
              <ProtectedRoute allowedRoles={['collector']}>
                <div>Collector Dashboard View</div>
              </ProtectedRoute>
            }
          />
          <Route
            path="/recycler/dashboard"
            element={
              <ProtectedRoute allowedRoles={['recycler']}>
                <div>Recycler Dashboard View</div>
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/dashboard"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <div>Admin Dashboard View</div>
              </ProtectedRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
}

describe('Auth & Role Routing Guards', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    sessionStorage.clear();
  });

  it('displays the Login page at / and /login for unauthenticated visitors', async () => {
    render(<TestAppRouter initialEntries={['/']} />);
    expect(await screen.findByText(/Sign in to EcoTrace/i)).toBeInTheDocument();
    expect(screen.queryByText(/Customer Dashboard View/i)).not.toBeInTheDocument();
  });

  it('displays Login page at /login when unauthenticated', async () => {
    render(<TestAppRouter initialEntries={['/login']} />);
    expect(await screen.findByText(/Sign in to EcoTrace/i)).toBeInTheDocument();
    expect(screen.queryByText(/Customer Dashboard View/i)).not.toBeInTheDocument();
  });

  it('shows loading state while /api/me verifies session and clears invalid token on 401', async () => {
    setStoredToken('stale-invalid-token');
    let rejectOrResolve!: (v: Response) => void;
    const pendingFetch = new Promise<Response>((res) => {
      rejectOrResolve = res;
    });
    vi.spyOn(globalThis, 'fetch').mockReturnValueOnce(pendingFetch);

    render(<TestAppRouter initialEntries={['/']} />);
    expect(screen.getByText(/Verifying session/i)).toBeInTheDocument();
    expect(screen.queryByText(/Customer Dashboard View/i)).not.toBeInTheDocument();

    rejectOrResolve(new Response(JSON.stringify({ detail: 'Invalid token' }), { status: 401 }));
    expect(await screen.findByText(/Sign in to EcoTrace/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(localStorage.getItem('ecotrace_access_token')).toBeNull();
    });
  });

  it('redirects unauthenticated direct access to protected dashboards back to /login', async () => {
    render(<TestAppRouter initialEntries={['/customer/dashboard']} />);
    expect(await screen.findByText(/Sign in to EcoTrace/i)).toBeInTheDocument();
    expect(screen.queryByText(/Customer Dashboard View/i)).not.toBeInTheDocument();
  });

  it('redirects authenticated Customer from / to Customer Dashboard after /api/me verification', async () => {
    setStoredToken('valid-customer-jwt');
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'u-cust',
          email: 'cust@example.com',
          full_name: 'Cust User',
          role: 'customer',
          is_active: true,
          is_approved: true,
          preferred_language: 'en',
        }),
        { status: 200 }
      )
    );

    render(<TestAppRouter initialEntries={['/']} />);
    expect(await screen.findByText(/Customer Dashboard View/i)).toBeInTheDocument();
  });

  it('redirects authenticated Admin to Admin Dashboard and blocks unauthorized role routes', async () => {
    setStoredToken('valid-admin-jwt');
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'u-admin',
          email: 'admin@example.com',
          full_name: 'Admin User',
          role: 'admin',
          is_active: true,
          is_approved: true,
          preferred_language: 'en',
        }),
        { status: 200 }
      )
    );

    render(<TestAppRouter initialEntries={['/customer/dashboard']} />);
    expect(await screen.findByText(/Admin Dashboard View/i)).toBeInTheDocument();
    expect(screen.queryByText(/Customer Dashboard View/i)).not.toBeInTheDocument();
  });

  it('rejects malformed or missing role from /api/me without defaulting to customer', async () => {
    setStoredToken('missing-role-jwt');
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'u-bad',
          email: 'bad@example.com',
          full_name: 'Bad Role',
          role: '',
        }),
        { status: 200 }
      )
    );

    render(<TestAppRouter initialEntries={['/customer/dashboard']} />);
    expect(await screen.findByText(/Sign in to EcoTrace/i)).toBeInTheDocument();
    expect(screen.queryByText(/Customer Dashboard View/i)).not.toBeInTheDocument();
  });

  it('redirects authenticated Collector and Recycler to their own dashboards', async () => {
    setStoredToken('valid-collector-jwt');
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'u-col',
          email: 'col@example.com',
          full_name: 'Collector User',
          role: 'collector',
          is_active: true,
          is_approved: true,
          preferred_language: 'en',
        }),
        { status: 200 }
      )
    );
    render(<TestAppRouter initialEntries={['/login']} />);
    expect(await screen.findByText(/Collector Dashboard View/i)).toBeInTheDocument();

    localStorage.clear();
    setStoredToken('valid-recycler-jwt');
    fetchSpy.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'u-rec',
          email: 'rec@example.com',
          full_name: 'Recycler User',
          role: 'recycler',
          is_active: true,
          is_approved: true,
          preferred_language: 'en',
        }),
        { status: 200 }
      )
    );
    render(<TestAppRouter initialEntries={['/']} />);
    expect(await screen.findByText(/Recycler Dashboard View/i)).toBeInTheDocument();
  });
});
