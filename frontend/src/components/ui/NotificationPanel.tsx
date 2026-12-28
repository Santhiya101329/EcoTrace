import { Bell, Check } from 'lucide-react';
import type { NotificationItem } from '../../types';
import { formatDateTime } from '../../utils/geo';

interface NotificationPanelProps {
  items: NotificationItem[];
  onMarkRead?: (id: string) => void;
}

export function NotificationPanel({ items, onMarkRead }: NotificationPanelProps) {
  return (
    <div className="w-80 max-w-[90vw] bg-white border border-eco-border rounded-[18px] shadow-soft overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 border-b border-eco-border bg-eco-bg/50">
        <span className="inline-flex items-center gap-2 text-sm font-bold text-eco-dark">
          <Bell className="w-4 h-4 text-eco-primary" />
          Notifications
        </span>
        <span className="text-xs font-semibold text-eco-muted">
          {items.filter((i) => !i.is_read).length} unread
        </span>
      </div>
      <div className="max-h-80 overflow-y-auto divide-y divide-eco-border/60">
        {!items.length ? (
          <p className="p-6 text-center text-sm text-eco-muted">No notifications stored yet.</p>
        ) : (
          items.map((n) => (
            <div
              key={n.id}
              className={`p-3.5 text-left transition-colors ${n.is_read ? 'bg-white' : 'bg-[#EFFBD8]/30'}`}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm font-semibold text-eco-dark">{n.title}</p>
                {!n.is_read && onMarkRead && (
                  <button
                    onClick={() => onMarkRead(n.id)}
                    aria-label="Mark notification as read"
                    className="p-1 rounded-full hover:bg-eco-bg text-eco-primary shrink-0"
                  >
                    <Check className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
              <p className="text-xs text-eco-muted mt-0.5">{n.body}</p>
              <p className="text-[11px] text-eco-muted/80 mt-1">
                {formatDateTime(n.created_at)} · Status: {n.delivery_status}
              </p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
