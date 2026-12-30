import { Bell, Check, CheckCheck, ChevronRight } from 'lucide-react';
import type { NotificationItem, UserRole } from '../../types';
import { formatDateTime } from '../../utils/geo';

interface NotificationPanelProps {
  items: NotificationItem[];
  role?: UserRole;
  loading?: boolean;
  onMarkRead?: (id: string) => void;
  onMarkAllRead?: () => void;
  onNotificationClick?: (item: NotificationItem) => void;
}

export function resolveNotificationTarget(
  role: UserRole | undefined,
  item: NotificationItem
): { path: string; label: string } {
  const type = (item.notification_type || '').toLowerCase();
  const entity = (item.related_entity_type || '').toLowerCase();

  if (role === 'collector') {
    if (entity === 'pickup_request' || type === 'assignment' || type === 'status_update') {
      return { path: '/collector/assignments', label: 'Assigned pickups' };
    }
    if (type === 'safety_sos' || entity === 'alert') {
      return { path: '/collector/safety', label: 'Safety center' };
    }
    if (type === 'complaint' || entity === 'complaint') {
      return { path: '/collector/complaints', label: 'Complaints' };
    }
    return { path: '/collector/dashboard', label: 'Collector dashboard' };
  }

  if (role === 'recycler') {
    if (type === 'certificate' || entity === 'certificate') {
      return { path: '/recycler/certificates', label: 'Certificates' };
    }
    if (entity === 'pickup_request' || type === 'status_update') {
      return { path: '/recycler/incoming', label: 'Incoming items' };
    }
    return { path: '/recycler/dashboard', label: 'Recycler dashboard' };
  }

  if (role === 'admin') {
    if (type === 'safety_sos' || entity === 'alert') {
      return { path: '/admin/safety-alerts', label: 'Safety alerts' };
    }
    if (type === 'complaint' || entity === 'complaint') {
      return { path: '/admin/complaints', label: 'Complaints' };
    }
    if (type === 'certificate' || entity === 'certificate') {
      return { path: '/admin/recyclers', label: 'Certificate queue' };
    }
    if (type === 'account') {
      return { path: '/admin/collectors', label: 'Collectors' };
    }
    if (entity === 'pickup_request' || type === 'status_update' || type === 'assignment') {
      return { path: '/admin/requests', label: 'Pickup requests' };
    }
    return { path: '/admin/dashboard', label: 'Admin dashboard' };
  }

  // Default / customer role
  if (type === 'complaint' || entity === 'complaint') {
    return { path: '/customer/complaints', label: 'Complaints' };
  }
  if (type === 'account') {
    return { path: '/customer/profile', label: 'Profile' };
  }
  if (
    type === 'certificate' ||
    entity === 'certificate' ||
    entity === 'pickup_request' ||
    type === 'status_update'
  ) {
    return { path: '/customer/items', label: 'My items' };
  }
  return { path: '/customer/dashboard', label: 'Customer dashboard' };
}

export function dedupeNotifications(items: NotificationItem[]): NotificationItem[] {
  const seen = new Set<string>();
  const unique: NotificationItem[] = [];
  for (const item of items) {
    if (!item?.id || seen.has(item.id)) continue;
    seen.add(item.id);
    unique.push(item);
  }
  return unique;
}

export function NotificationPanel({
  items,
  role,
  loading = false,
  onMarkRead,
  onMarkAllRead,
  onNotificationClick,
}: NotificationPanelProps) {
  const uniqueItems = dedupeNotifications(items);
  const unreadCount = uniqueItems.filter((i) => !i.is_read).length;

  return (
    <div
      className="w-full sm:w-96 max-w-full bg-white border border-eco-border rounded-[18px] shadow-soft overflow-hidden"
      role="region"
      aria-label="Notifications panel"
    >
      <div className="flex items-center justify-between gap-2 px-4 py-3 border-b border-eco-border bg-eco-bg/50">
        <span className="inline-flex items-center gap-2 text-sm font-bold text-eco-dark">
          <Bell className="w-4 h-4 text-eco-primary" />
          Notifications
        </span>
        <div className="flex items-center gap-2">
          <span
            data-testid="panel-unread-count"
            className="text-xs font-semibold text-eco-muted"
          >
            {unreadCount} unread
          </span>
          {unreadCount > 0 && onMarkAllRead && (
            <button
              type="button"
              onClick={onMarkAllRead}
              className="inline-flex items-center gap-1 text-xs font-bold text-eco-primary hover:underline px-2 py-1 rounded-[8px] hover:bg-white"
            >
              <CheckCheck className="w-3.5 h-3.5" />
              Mark all read
            </button>
          )}
        </div>
      </div>
      <div className="max-h-[65vh] sm:max-h-80 overflow-y-auto divide-y divide-eco-border/60">
        {loading && !uniqueItems.length ? (
          <p className="p-6 text-center text-sm text-eco-muted">Loading notifications...</p>
        ) : !uniqueItems.length ? (
          <p className="p-6 text-center text-sm text-eco-muted">No notifications stored yet.</p>
        ) : (
          uniqueItems.map((n) => {
            const target = resolveNotificationTarget(role, n);
            return (
              <div
                key={n.id}
                className={`transition-colors ${
                  n.is_read ? 'bg-white hover:bg-eco-bg/40' : 'bg-[#EFFBD8]/40 hover:bg-[#EFFBD8]/65'
                }`}
              >
                <div className="flex items-start gap-2 p-3.5">
                  <button
                    type="button"
                    onClick={() => {
                      if (onNotificationClick) {
                        onNotificationClick(n);
                      } else if (!n.is_read && onMarkRead) {
                        onMarkRead(n.id);
                      }
                    }}
                    className="flex-1 min-w-0 text-left focus:outline-none"
                    aria-label={`Open notification: ${n.title}`}
                  >
                    <div className="flex items-center gap-2">
                      {!n.is_read && (
                        <span
                          aria-hidden="true"
                          className="w-2 h-2 rounded-full bg-eco-primary shrink-0"
                        />
                      )}
                      <p
                        className={`text-sm truncate ${
                          n.is_read ? 'font-medium text-eco-dark' : 'font-bold text-eco-dark'
                        }`}
                      >
                        {n.title}
                      </p>
                      <span
                        className={`shrink-0 text-[10px] font-bold uppercase px-1.5 py-0.5 rounded-full ${
                          n.is_read
                            ? 'bg-eco-bg text-eco-muted'
                            : 'bg-[#E5F7ED] text-eco-primary'
                        }`}
                      >
                        {n.is_read ? 'Read' : 'Unread'}
                      </span>
                    </div>
                    <p className="text-xs text-eco-muted mt-1 line-clamp-2">{n.body}</p>
                    <div className="flex items-center justify-between gap-2 mt-1.5">
                      <p className="text-[11px] text-eco-muted/80">
                        {formatDateTime(n.created_at)}
                      </p>
                      <span className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-eco-primary">
                        {target.label}
                        <ChevronRight className="w-3 h-3" />
                      </span>
                    </div>
                  </button>

                  {!n.is_read && onMarkRead && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onMarkRead(n.id);
                      }}
                      aria-label="Mark notification as read"
                      title="Mark as read"
                      className="p-1.5 rounded-full hover:bg-eco-bg text-eco-primary shrink-0 mt-0.5"
                    >
                      <Check className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
