import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './hooks/useAuth';
import { PublicLayout } from './layouts/PublicLayout';
import { DashboardLayout } from './layouts/DashboardLayout';
import { ProtectedRoute } from './routes/ProtectedRoute';
import { PublicRoute } from './routes/PublicRoute';

import { HomePage } from './pages/public/HomePage';
import { LoginPage } from './pages/public/LoginPage';
import { RegisterPage } from './pages/public/RegisterPage';
import { TrackPassportPage } from './pages/public/TrackPassportPage';
import { ForBusinessPage } from './pages/public/ForBusinessPage';
import { HelpPage } from './pages/public/HelpPage';

import { CustomerDashboard } from './pages/customer/CustomerDashboard';
import { BookPickupPage } from './pages/customer/BookPickupPage';
import { MyItemsPage } from './pages/customer/MyItemsPage';
import { ComplaintsPage } from './pages/customer/CustomerComplaintsPage';
import { ProfilePage } from './pages/customer/CustomerProfilePage';

import { CollectorDashboard } from './pages/collector/CollectorDashboard';
import { AssignedPickupsPage } from './pages/collector/AssignedPickupsPage';
import { ActiveTripPage } from './pages/collector/ActiveTripPage';
import { CollectorSafetyPage } from './pages/collector/CollectorSafetyPage';

import { RecyclerWorkspacePage } from './pages/recycler/RecyclerWorkspacePage';

import { AdminDashboard } from './pages/admin/AdminDashboard';
import {
  AdminAuditLogsPage,
  AdminBulkPickupPage,
  AdminCollectorsPage,
  AdminComplaintsPage,
  AdminRecyclersPage,
  AdminReportsPage,
  AdminRequestsPage,
  AdminSafetyAlertsPage,
} from './pages/admin/AdminOperationsPages';

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Routes */}
          <Route element={<PublicLayout />}>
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
              path="/register"
              element={
                <PublicRoute>
                  <RegisterPage />
                </PublicRoute>
              }
            />
            <Route path="/overview" element={<HomePage />} />
            <Route path="/track" element={<TrackPassportPage />} />
            <Route path="/for-business" element={<ForBusinessPage />} />
            <Route path="/help" element={<HelpPage />} />
          </Route>

          {/* Customer Portal */}
          <Route
            path="/customer"
            element={
              <ProtectedRoute allowedRoles={['customer']}>
                <DashboardLayout role="customer" />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<CustomerDashboard />} />
            <Route path="book" element={<BookPickupPage />} />
            <Route path="items" element={<MyItemsPage />} />
            <Route path="complaints" element={<ComplaintsPage roleType="customer" />} />
            <Route path="profile" element={<ProfilePage />} />
          </Route>

          {/* Collector Portal */}
          <Route
            path="/collector"
            element={
              <ProtectedRoute allowedRoles={['collector']}>
                <DashboardLayout role="collector" />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<CollectorDashboard />} />
            <Route path="assignments" element={<AssignedPickupsPage />} />
            <Route path="trip" element={<ActiveTripPage />} />
            <Route path="history" element={<AssignedPickupsPage historyOnly />} />
            <Route path="complaints" element={<ComplaintsPage roleType="collector" />} />
            <Route path="safety" element={<CollectorSafetyPage />} />
            <Route path="profile" element={<ProfilePage />} />
          </Route>

          {/* Recycler Portal */}
          <Route
            path="/recycler"
            element={
              <ProtectedRoute allowedRoles={['recycler']}>
                <DashboardLayout role="recycler" />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<RecyclerWorkspacePage section="dashboard" />} />
            <Route path="incoming" element={<RecyclerWorkspacePage section="incoming" />} />
            <Route path="scan" element={<RecyclerWorkspacePage section="scan" />} />
            <Route path="received" element={<RecyclerWorkspacePage section="received" />} />
            <Route path="processing" element={<RecyclerWorkspacePage section="processing" />} />
            <Route path="certificates" element={<RecyclerWorkspacePage section="certificates" />} />
            <Route path="profile" element={<ProfilePage />} />
          </Route>

          {/* Admin Portal */}
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <DashboardLayout role="admin" />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<AdminDashboard />} />
            <Route path="requests" element={<AdminRequestsPage />} />
            <Route path="collectors" element={<AdminCollectorsPage />} />
            <Route path="recyclers" element={<AdminRecyclersPage />} />
            <Route path="complaints" element={<AdminComplaintsPage />} />
            <Route path="safety-alerts" element={<AdminSafetyAlertsPage />} />
            <Route path="bulk" element={<AdminBulkPickupPage />} />
            <Route path="reports" element={<AdminReportsPage />} />
            <Route path="audit-logs" element={<AdminAuditLogsPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
