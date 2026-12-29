import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Factory,
  MessageSquareWarning,
  RefreshCw,
  Scale,
  ShieldAlert,
  Truck,
  Users,
} from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { StatCard } from '../../components/ui/StatCard';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { ErrorState, LoadingSpinner } from '../../components/ui/States';
import { apiRequest } from '../../services/api';
import { SAMPLE_ALERTS, SAMPLE_PICKUPS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type { PickupRequestRecord, SafetyAlertRecord } from '../../types';
import { formatDateTime } from '../../utils/geo';

interface AdminRecentActivity {
  id: string;
  action: string;
  actor_role: string;
  actor_email?: string | null;
  entity_type: string;
  entity_id?: string | null;
  created_at: string;
}

interface AdminStats {
  total_customers: number;
  total_collectors: number;
  total_recyclers: number;
  pending_collector_approvals: number;
  pending_recycler_approvals: number;
  total_pickups: number;
  pending_requests: number;
  active_pickups: number;
  completed_pickups: number;
  open_complaints: number;
  items_processed: number;
  unassigned_requests: number;
  open_safety_alerts: number;
  pending_certificates: number;
  total_ewaste_collected_kg: number;
  recent_activity: AdminRecentActivity[];
  queue_stats: {
    queued: number;
    processing: number;
    completed: number;
    failed: number;
    needs_review: number;
  };
}

export function AdminDashboard() {
  const { isPreviewMode } = useAuth();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [requests, setRequests] = useState<PickupRequestRecord[]>([]);
  const [alerts, setAlerts] = useState<SafetyAlertRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async (silent = false) => {
    if (isPreviewMode) {
      setStats({
        total_customers: 12,
        total_collectors: 4,
        total_recyclers: 2,
        pending_collector_approvals: 1,
        pending_recycler_approvals: 0,
        total_pickups: 3,
        pending_requests: 1,
        active_pickups: 1,
        completed_pickups: 1,
        open_complaints: 1,
        items_processed: 1,
        unassigned_requests: 0,
        open_safety_alerts: 1,
        pending_certificates: 0,
        total_ewaste_collected_kg: 18.4,
        recent_activity: [],
        queue_stats: { queued: 0, processing: 0, completed: 3, failed: 0, needs_review: 1 },
      });
      setRequests(SAMPLE_PICKUPS);
      setAlerts(SAMPLE_ALERTS);
      return;
    }
    if (!silent) setLoading(true);
    setError(null);
    try {
      const [s, r, a] = await Promise.all([
        apiRequest<AdminStats>('/admin/dashboard'),
        apiRequest<PickupRequestRecord[]>('/admin/requests?limit=25'),
        apiRequest<SafetyAlertRecord[]>('/admin/safety-alerts'),
      ]);
      setStats(s);
      setRequests(r);
      setAlerts(a);
    } catch (err: any) {
      if (!silent) {
        setStats(null);
        setError(err?.message || 'Unable to load Admin overview statistics.');
      }
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    load(false);
    if (isPreviewMode) return;
    const timer = window.setInterval(() => {
      if (typeof document === 'undefined' || !document.hidden) {
        load(true);
      }
    }, 15000);
    return () => window.clearInterval(timer);
  }, [isPreviewMode]);

  const drainQueue = async () => {
    if (isPreviewMode) {
      setMsg('Sample Preview: Background queue worker runs via FastAPI/PostgreSQL.');
      return;
    }
    try {
      const res = await apiRequest<{ processed_jobs: number }>('/admin/queue/drain', { method: 'POST' });
      setMsg(`Processed ${res.processed_jobs} queued job(s).`);
      await load();
    } catch (err: any) {
      setMsg(err?.message || 'Queue drain failed.');
    }
  };

  const openAlerts = alerts.filter((a) => a.status === 'open');
  const needsReview = requests.filter((r) => r.status === 'needs_review');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Admin Dashboard</h1>
          <p className="text-sm text-eco-muted">
            Live platform overview across users, pickup operations, approvals, safety alerts, and audit activity.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={drainQueue}>
          <RefreshCw className="w-4 h-4" />
          Process queue now
        </Button>
      </div>

      {msg && (
        <div className="p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm font-semibold text-eco-primary">
          {msg}
        </div>
      )}

      {error && <ErrorState message={error} onRetry={load} />}
      {loading && !stats && <LoadingSpinner label="Loading live platform metrics..." />}

      {openAlerts.length > 0 && (
        <div className="p-4 rounded-[18px] bg-[#FDECEC] border border-[#F2B8B5] flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-6 h-6 text-eco-danger shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-extrabold text-eco-danger">
                {openAlerts.length} unresolved safety alert(s)
              </p>
              <p className="text-xs text-eco-dark">{openAlerts[0].message}</p>
            </div>
          </div>
          <Link to="/admin/safety-alerts">
            <Button size="sm" variant="danger">Review alerts</Button>
          </Link>
        </div>
      )}

      {/* Primary Platform Overview Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard title="Total Customers" value={stats?.total_customers ?? 0} icon={<Users className="w-5 h-5" />} />
        <StatCard
          title="Total Collectors"
          value={stats?.total_collectors ?? 0}
          subtitle={`Pending approvals: ${stats?.pending_collector_approvals ?? 0}`}
          icon={<Truck className="w-5 h-5" />}
        />
        <StatCard
          title="Total Recyclers"
          value={stats?.total_recyclers ?? 0}
          subtitle={`Pending approvals: ${stats?.pending_recycler_approvals ?? 0}`}
          icon={<Factory className="w-5 h-5" />}
        />
        <StatCard
          title="Pickup Requests"
          value={stats?.total_pickups ?? 0}
          subtitle={`Pending: ${stats?.pending_requests ?? 0} · Completed: ${stats?.completed_pickups ?? 0}`}
          accent="warning"
          icon={<ClipboardList className="w-5 h-5" />}
        />
        <StatCard
          title="E-Waste Collected"
          value={`${stats?.total_ewaste_collected_kg ?? 0} kg`}
          subtitle={`Processed: ${stats?.items_processed ?? 0}`}
          accent="green"
          icon={<Scale className="w-5 h-5" />}
        />
      </div>

      {/* Operational Exception Counters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Pending / needs review" value={stats?.pending_requests ?? 0} accent="warning" icon={<ClipboardList className="w-5 h-5" />} />
        <StatCard title="Active pickups" value={stats?.active_pickups ?? 0} icon={<Truck className="w-5 h-5" />} />
        <StatCard title="Open complaints" value={stats?.open_complaints ?? 0} accent="danger" icon={<MessageSquareWarning className="w-5 h-5" />} />
        <StatCard title="Completed / processed" value={stats?.completed_pickups ?? 0} accent="green" icon={<CheckCircle2 className="w-5 h-5" />} />
      </div>

      {/* Persistent Job Queue Monitor */}
      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">Automated Job Queue Health</h2>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            { label: 'Queued', value: stats?.queue_stats.queued ?? 0, tone: 'bg-eco-bg text-eco-dark' },
            { label: 'Processing', value: stats?.queue_stats.processing ?? 0, tone: 'bg-[#E8F3F8] text-[#11516B]' },
            { label: 'Completed', value: stats?.queue_stats.completed ?? 0, tone: 'bg-[#E5F7ED] text-eco-primary' },
            { label: 'Failed', value: stats?.queue_stats.failed ?? 0, tone: 'bg-[#FDECEC] text-eco-danger' },
            { label: 'Needs Review', value: stats?.queue_stats.needs_review ?? 0, tone: 'bg-[#FFF7E6] text-eco-warning' },
          ].map((q) => (
            <div key={q.label} className={`rounded-[12px] p-4 ${q.tone}`}>
              <p className="text-xs font-semibold opacity-80">{q.label}</p>
              <p className="text-2xl font-extrabold mt-0.5">{q.value}</p>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Exception Review Queue */}
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-eco-dark flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-eco-warning" />
              Exceptions Needing Manual Review
            </h2>
            <Link to="/admin/requests" className="text-sm font-semibold text-eco-primary hover:underline">
              View all requests
            </Link>
          </div>
          {!needsReview.length ? (
            <p className="text-sm text-eco-muted">No exceptions awaiting review right now.</p>
          ) : (
            <div className="divide-y divide-eco-border/70">
              {needsReview.map((r) => (
                <div key={r.id} className="py-3.5 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-bold text-eco-dark">{r.item_name} ({r.request_code})</p>
                    <p className="text-xs text-eco-muted">{r.validation_notes || 'Flagged for manual verification.'}</p>
                  </div>
                  <StatusBadge status={r.status} />
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Recent Activity */}
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-eco-dark flex items-center gap-2">
              <Activity className="w-5 h-5 text-eco-primary" />
              Recent Activity
            </h2>
            <Link to="/admin/audit-logs" className="text-sm font-semibold text-eco-primary hover:underline">
              View audit logs
            </Link>
          </div>
          {!stats?.recent_activity?.length ? (
            <p className="text-sm text-eco-muted">No recent audit events recorded yet.</p>
          ) : (
            <div className="divide-y divide-eco-border/70">
              {stats.recent_activity.map((ev) => (
                <div key={ev.id} className="py-2.5 flex items-center justify-between gap-3 text-xs">
                  <div>
                    <p className="font-mono font-bold text-eco-primary">{ev.action}</p>
                    <p className="text-eco-muted">
                      {ev.actor_email || ev.actor_role} · {ev.entity_type}
                    </p>
                  </div>
                  <span className="text-eco-muted whitespace-nowrap">{formatDateTime(ev.created_at)}</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
