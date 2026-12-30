import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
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
import {
  dedupeNotifications,
  NotificationPanel,
  resolveNotificationTarget,
} from '../components/ui/NotificationPanel';
import { AiChatbot } from '../components/chatbot/AiChatbot';
import { apiRequest } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { formatDateTime } from '../utils/geo';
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
  const [notifLoading, setNotifLoading] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [activeNotification, setActiveNotification] = useState<NotificationItem | null>(null);
  const readIdsRef = useRef<Set<string>>(new Set());
  const readAllTimestampRef = useRef<number>(0);
  const notifContainerRef = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const navItems = ROLE_NAV[role];

  // Close mobile sidebar drawer cleanly whenever route changes
  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  // Reset read-tracking caches when active user changes
  useEffect(() => {
    readIdsRef.current.clear();
    readAllTimestampRef.current = 0;
    setActiveNotification(null);
  }, [user?.id]);

  // Support Escape key for closing mobile drawer and notification panel
  useEffect(() => {
    if (!sidebarOpen && !notifOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSidebarOpen(false);
        setNotifOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [sidebarOpen, notifOpen]);

  // Close notification panel when clicking outside on desktop/mobile
  useEffect(() => {
    if (!notifOpen) return;
    const onPointerDown = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node | null;
      if (notifContainerRef.current && target && !notifContainerRef.current.contains(target)) {
        setNotifOpen(false);
      }
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('touchstart', onPointerDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('touchstart', onPointerDown);
    };
  }, [notifOpen]);

  const loadNotifications = useCallback(
    async (showLoader = false) => {
      if (isPreviewMode || !user) {
        setNotifications([]);
        return;
      }
      if (showLoader) setNotifLoading(true);
      const requestStartedAt = Date.now();
      try {
        const fetched = await apiRequest<NotificationItem[]>('/notifications');
        const normalized = dedupeNotifications(Array.isArray(fetched) ? fetched : []).map((n) => {
          const markedViaSingle = readIdsRef.current.has(n.id);
          const markedViaReadAll =
            readAllTimestampRef.current > 0 && requestStartedAt <= readAllTimestampRef.current;
          if (!n.is_read && (markedViaSingle || markedViaReadAll)) {
            return { ...n, is_read: true, delivery_status: 'delivered' };
          }
          return n;
        });
        setNotifications(normalized);
      } catch {
        // Retain last loaded notifications on transient fetch error
      } finally {
        if (showLoader) setNotifLoading(false);
      }
    },
    [isPreviewMode, user]
  );

  useEffect(() => {
    void loadNotifications(false);
  }, [loadNotifications]);

  // Refresh notifications when panel opens or browser tab regains focus
  useEffect(() => {
    if (notifOpen) {
      void loadNotifications(notifications.length === 0);
    }
  }, [notifOpen, loadNotifications]);

  useEffect(() => {
    if (isPreviewMode || !user) return;
    const onFocus = () => {
      void loadNotifications(false);
    };
    const interval = window.setInterval(() => {
      void loadNotifications(false);
    }, 30000);
    window.addEventListener('focus', onFocus);
    return () => {
      window.clearInterval(interval);
      window.removeEventListener('focus', onFocus);
    };
  }, [isPreviewMode, user, loadNotifications]);

  const handleMarkRead = async (id: string) => {
    readIdsRef.current.add(id);
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, is_read: true, delivery_status: 'delivered' } : n))
    );
    setActiveNotification((prev) =>
      prev && prev.id === id ? { ...prev, is_read: true, delivery_status: 'delivered' } : prev
    );

    if (isPreviewMode || !user) return;
    try {
      const updated = await apiRequest<NotificationItem>(`/notifications/${encodeURIComponent(id)}/read`, {
        method: 'POST',
      });
      setNotifications((prev) =>
        prev.map((n) =>
          n.id === id
            ? {
                ...n,
                ...(updated || {}),
                is_read: true,
                delivery_status: updated?.delivery_status || 'delivered',
              }
            : n
        )
      );
    } catch {
      readIdsRef.current.delete(id);
      void loadNotifications(false);
    }
  };

  const handleMarkAllRead = async () => {
    readAllTimestampRef.current = Date.now();
    setNotifications((prev) => {
      prev.forEach((n) => readIdsRef.current.add(n.id));
      return prev.map((n) => ({ ...n, is_read: true, delivery_status: 'delivered' }));
    });
    setActiveNotification((prev) =>
      prev ? { ...prev, is_read: true, delivery_status: 'delivered' } : prev
    );

    if (isPreviewMode || !user) return;
    try {
      await apiRequest('/notifications/read-all', { method: 'POST' });
    } catch {
      readAllTimestampRef.current = 0;
      void loadNotifications(false);
    }
  };

  const handleNotificationClick = (item: NotificationItem) => {
    const readItem: NotificationItem = {
      ...item,
      is_read: true,
      delivery_status: 'delivered',
    };
    setNotifOpen(false);
    setActiveNotification(readItem);

    if (!item.is_read) {
      void handleMarkRead(item.id);
    }

    const target = resolveNotificationTarget(role, readItem);
    if (location.pathname !== target.path) {
      navigate(target.path);
    }
  };

  const uniqueNotifications = dedupeNotifications(notifications);
  const unreadCount = uniqueNotifications.filter((n) => !n.is_read).length;

  const handleSignOut = async () => {
    setSidebarOpen(false);
    setNotifOpen(false);
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="min-h-screen flex bg-eco-bg [overflow-x:clip]">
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
            type="button"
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
        <div
          id="mobile-sidebar-drawer"
          role="dialog"
          aria-modal="true"
          aria-label={`${role} mobile navigation`}
          className="fixed inset-0 z-50 lg:hidden flex"
        >
          <div
            className="fixed inset-0 bg-eco-dark/50"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative w-72 max-w-[82vw] h-[100dvh] bg-eco-dark text-white flex flex-col z-10 shadow-soft">
            <div className="h-16 sm:h-20 px-5 flex items-center justify-between border-b border-white/10 shrink-0">
              <Link to="/" onClick={() => setSidebarOpen(false)}>
                <EcoTraceLogo inverted size="sm" />
              </Link>
              <button
                type="button"
                onClick={() => setSidebarOpen(false)}
                aria-label="Close sidebar"
                className="p-2 rounded-[10px] text-white hover:bg-white/10"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="px-4 py-3 shrink-0">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 text-eco-lime text-xs font-bold uppercase tracking-wider">
                {role} Portal
              </span>
            </div>
            <nav
              className="flex-1 min-h-0 px-3 pb-3 space-y-1 overflow-y-auto"
              aria-label={`${role} mobile sidebar navigation`}
            >
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setSidebarOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-4 py-2.5 rounded-[12px] text-sm font-semibold transition-colors ${
                      isActive
                        ? 'bg-eco-lime text-eco-dark'
                        : 'text-white/85 hover:bg-white/10 hover:text-white'
                    }`
                  }
                >
                  {item.icon}
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </nav>
            <div className="p-4 border-t border-white/10 shrink-0">
              <button
                type="button"
                onClick={handleSignOut}
                className="w-full flex items-center gap-2.5 px-4 py-2.5 rounded-[12px] text-sm font-semibold text-white/85 hover:bg-white/10 hover:text-white transition-colors"
              >
                <LogOut className="w-4 h-4" />
                <span>Sign out</span>
              </button>
            </div>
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
              type="button"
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

        <header className="sticky top-0 z-30 h-16 lg:h-20 bg-white border-b border-eco-border px-3 sm:px-6 flex items-center justify-between gap-3 sm:gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              className="lg:hidden shrink-0 inline-flex items-center justify-center gap-1.5 px-2.5 h-10 rounded-[12px] border border-eco-border bg-white text-eco-dark hover:bg-eco-bg transition-colors"
              onClick={() => {
                setNotifOpen(false);
                setSidebarOpen(true);
              }}
              aria-label="Open menu"
              aria-expanded={sidebarOpen}
              aria-controls="mobile-sidebar-drawer"
            >
              <Menu className="w-5 h-5 shrink-0" />
              <span className="text-xs font-bold">Menu</span>
            </button>
            <div className="min-w-0">
              <p className="text-sm font-bold text-eco-dark truncate">
                {user?.full_name || 'EcoTrace User'}
              </p>
              <p className="text-xs text-eco-muted capitalize truncate">{role} workspace</p>
            </div>
          </div>

          <div ref={notifContainerRef} className="flex items-center gap-3 relative shrink-0">
            <button
              type="button"
              onClick={() => {
                setSidebarOpen(false);
                setNotifOpen((v) => !v);
              }}
              aria-label="Toggle notifications"
              aria-expanded={notifOpen}
              className="relative w-10 h-10 rounded-full border border-eco-border bg-white flex items-center justify-center text-eco-dark hover:bg-eco-bg"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span
                  data-testid="notification-badge"
                  className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-eco-primary text-white text-[10px] font-bold flex items-center justify-center"
                >
                  {unreadCount}
                </span>
              )}
            </button>
            {notifOpen && (
              <div className="fixed inset-x-3 top-20 sm:inset-x-auto sm:absolute sm:right-0 sm:top-12 z-50">
                <NotificationPanel
                  items={uniqueNotifications}
                  role={role}
                  loading={notifLoading}
                  onMarkRead={handleMarkRead}
                  onMarkAllRead={handleMarkAllRead}
                  onNotificationClick={handleNotificationClick}
                />
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto min-w-0">
          {activeNotification && (
            <div
              role="region"
              aria-label="Opened notification"
              className="mb-5 p-4 rounded-[16px] bg-white border border-eco-primary/30 shadow-card flex flex-wrap items-start justify-between gap-3"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold bg-[#E5F7ED] text-eco-primary">
                    Read
                  </span>
                  <h2 className="text-sm font-bold text-eco-dark">{activeNotification.title}</h2>
                </div>
                <p className="text-sm text-eco-muted mt-1">{activeNotification.body}</p>
                <p className="text-[11px] text-eco-muted/80 mt-1">
                  {formatDateTime(activeNotification.created_at)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveNotification(null)}
                aria-label="Dismiss notification details"
                className="p-1.5 rounded-[10px] text-eco-muted hover:bg-eco-bg hover:text-eco-dark shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
          <Outlet />
        </main>
      </div>

      <AiChatbot />
    </div>
  );
}
