import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart3,
  Bell,
  Boxes,
  CheckSquare,
  ClipboardList,
  Factory,
  FileBadge2,
  History,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  MessageSquareWarning,
  PackagePlus,
  QrCode,
  ScrollText,
  ShieldAlert,
  Truck,
  UserCircle2,
  Users,
  X,
} from 'lucide-react';
import { EcoTraceLogo } from '../components/ui/EcoTraceLogo';
import { NotificationPanel } from '../components/ui/NotificationPanel';
import { AiChatbot } from '../components/chatbot/AiChatbot';
import { apiRequest } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import type { NotificationItem, UserRole } from '../types';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
}

const ROLE_NAV: Record<UserRole, NavItem[]> = {
  customer: [
    { to: '/customer/dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { to: '/customer/book', label: 'Book pickup', icon: <PackagePlus className="w-4 h-4" /> },
    { to: '/customer/items', label: 'My items', icon: <QrCode className="w-4 h-4" /> },
    { to: '/customer/complaints', label: 'Complaints', icon: <MessageSquareWarning className="w-4 h-4" /> },
    { to: '/customer/profile', label: 'Profile', icon: <UserCircle2 className="w-4 h-4" /> },
  ],
  collector: [
    { to: '/collector/dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { to: '/collector/assignments', label: 'Assigned pickups', icon: <ClipboardList className="w-4 h-4" /> },
    { to: '/collector/trip', label: 'Active trip', icon: <MapPin className="w-4 h-4" /> },
    { to: '/collector/history', label: 'Pickup history', icon: <History className="w-4 h-4" /> },
    { to: '/collector/complaints', label: 'Complaints', icon: <MessageSquareWarning className="w-4 h-4" /> },
    { to: '/collector/safety', label: 'Safety', icon: <ShieldAlert className="w-4 h-4" /> },
    { to: '/collector/profile', label: 'Profile', icon: <UserCircle2 className="w-4 h-4" /> },
  ],
  recycler: [
    { to: '/recycler/dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { to: '/recycler/incoming', label: 'Incoming items', icon: <Truck className="w-4 h-4" /> },
    { to: '/recycler/scan', label: 'Scan QR', icon: <QrCode className="w-4 h-4" /> },
    { to: '/recycler/received', label: 'Received items', icon: <CheckSquare className="w-4 h-4" /> },
    { to: '/recycler/processing', label: 'Processing records', icon: <Factory className="w-4 h-4" /> },
    { to: '/recycler/certificates', label: 'Certificates', icon: <FileBadge2 className="w-4 h-4" /> },
    { to: '/recycler/profile', label: 'Profile', icon: <UserCircle2 className="w-4 h-4" /> },
  ],
  admin: [
    { to: '/admin/dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { to: '/admin/requests', label: 'Requests', icon: <ClipboardList className="w-4 h-4" /> },
    { to: '/admin/collectors', label: 'Collectors', icon: <Users className="w-4 h-4" /> },
    { to: '/admin/recyclers', label: 'Recyclers', icon: <Factory className="w-4 h-4" /> },
    { to: '/admin/complaints', label: 'Complaints', icon: <MessageSquareWarning className="w-4 h-4" /> },
    { to: '/admin/safety-alerts', label: 'Safety Alerts', icon: <ShieldAlert className="w-4 h-4" /> },
    { to: '/admin/bulk', label: 'Bulk Pickup', icon: <Boxes className="w-4 h-4" /> },
    { to: '/admin/reports', label: 'Reports', icon: <BarChart3 className="w-4 h-4" /> },
    { to: '/admin/audit-logs', label: 'Audit Logs', icon: <ScrollText className="w-4 h-4" /> },
  ],
};

export function DashboardLayout({ role }: { role: UserRole }) {
  const { user, isPreviewMode, logout, exitPreviewMode } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const navigate = useNavigate();

  const navItems = ROLE_NAV[role];

  useEffect(() => {
    if (isPreviewMode || !user) {
      setNotifications([]);
      return;
    }
    apiRequest<NotificationItem[]>('/notifications')
      .then(setNotifications)
      .catch(() => undefined);
  }, [isPreviewMode, user]);

  const handleMarkRead = async (id: string) => {
    try {
      await apiRequest(`/notifications/${id}/read`, { method: 'POST' });
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true, delivery_status: 'delivered' } : n))
      );
    } catch {
      // ignore transient error
    }
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const handleSignOut = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="min-h-screen flex bg-eco-bg">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col w-64 shrink-0 bg-eco-dark text-white border-r border-white/10">
        <div className="h-20 px-6 flex items-center border-b border-white/10">
          <Link to="/">
            <EcoTraceLogo inverted size="sm" />
          </Link>
        </div>
        <div className="px-4 py-4">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 text-eco-lime text-xs font-bold uppercase tracking-wider">
            {role} Portal
          </span>
        </div>
        <nav className="flex-1 px-3 space-y-1 overflow-y-auto" aria-label={`${role} sidebar navigation`}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-2.5 rounded-[12px] text-sm font-semibold transition-colors ${
                  isActive
                    ? 'bg-eco-lime text-eco-dark'
                    : 'text-white/80 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-white/10">
          <button
            onClick={handleSignOut}
            className="w-full flex items-center gap-2.5 px-4 py-2.5 rounded-[12px] text-sm font-semibold text-white/80 hover:bg-white/10 hover:text-white transition-colors"
          >
            <LogOut className="w-4 h-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-eco-dark/50" onClick={() => setSidebarOpen(false)} />
          <aside className="relative w-72 max-w-[80vw] bg-eco-dark text-white flex flex-col z-10">
            <div className="h-20 px-5 flex items-center justify-between border-b border-white/10">
              <EcoTraceLogo inverted size="sm" />
              <button onClick={() => setSidebarOpen(false)} aria-label="Close sidebar" className="p-2">
                <X className="w-5 h-5" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setSidebarOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-4 py-2.5 rounded-[12px] text-sm font-semibold ${
                      isActive ? 'bg-eco-lime text-eco-dark' : 'text-white/80 hover:bg-white/10'
                    }`
                  }
                >
                  {item.icon}
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {isPreviewMode && (
          <div className="bg-[#FFF7E6] border-b border-[#F0D599] px-4 py-2 text-xs text-eco-warning font-semibold flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              Sample Preview Mode — displaying demonstration data, NOT live database records.
            </span>
            <button
              onClick={() => {
                exitPreviewMode();
                navigate('/login');
              }}
              className="underline hover:text-eco-dark"
            >
              Sign in with live backend
            </button>
          </div>
        )}

        {!isPreviewMode && user && !user.is_approved && (
          <div className="bg-[#FFF7E6] border-b border-[#F0D599] px-4 py-2 text-xs text-eco-warning font-semibold flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            Account pending Admin approval — operational actions remain locked until an Admin approves your account.
          </div>
        )}

        <header className="h-20 bg-white border-b border-eco-border px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden p-2 rounded-[12px] border border-eco-border hover:bg-eco-bg"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <p className="text-sm font-bold text-eco-dark truncate">
                {user?.full_name || 'EcoTrace User'}
              </p>
              <p className="text-xs text-eco-muted capitalize truncate">{role} workspace</p>
            </div>
          </div>

          <div className="flex items-center gap-3 relative">
            <button
              onClick={() => setNotifOpen((v) => !v)}
              aria-label="Toggle notifications"
              className="relative w-10 h-10 rounded-full border border-eco-border flex items-center justify-center text-eco-dark hover:bg-eco-bg"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-eco-primary text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </button>
            {notifOpen && (
              <div className="absolute right-0 top-12 z-40">
                <NotificationPanel items={notifications} onMarkRead={handleMarkRead} />
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      <AiChatbot />
    </div>
  );
}
