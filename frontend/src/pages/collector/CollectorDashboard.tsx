import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, ClipboardList, MapPin, ShieldAlert } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { StatCard } from '../../components/ui/StatCard';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { ErrorState, LoadingSpinner } from '../../components/ui/States';
import { apiRequest } from '../../services/api';
import { SAMPLE_ASSIGNMENTS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type { AssignmentRecord } from '../../types';

export function CollectorDashboard() {
  const { isPreviewMode } = useAuth();
  const [assignments, setAssignments] = useState<AssignmentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    if (isPreviewMode) {
      setAssignments(SAMPLE_ASSIGNMENTS);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<AssignmentRecord[]>('/collector/assignments');
      setAssignments(data);
    } catch (err: any) {
      setError(err?.message || 'Unable to load collector assignments.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode]);

  const active = assignments.filter((a) => a.is_active);
  const completed = assignments.filter((a) => a.status === 'completed');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Collector Dashboard</h1>
          <p className="text-sm text-eco-muted">
            GPS location is requested only during active assigned trips—never tracked in the background without consent.
          </p>
        </div>
        <Link to="/collector/safety">
          <Button variant="danger">
            <ShieldAlert className="w-4 h-4" />
            Safety / SOS
          </Button>
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
        <StatCard title="Active assignments" value={active.length} icon={<ClipboardList className="w-5 h-5" />} />
        <StatCard title="On-the-way trips" value={active.filter((a) => a.status === 'on_the_way' || a.status === 'arrived').length} accent="warning" icon={<MapPin className="w-5 h-5" />} />
        <StatCard title="Completed pickups" value={completed.length} accent="green" icon={<CheckCircle2 className="w-5 h-5" />} />
      </div>

      {loading && <LoadingSpinner label="Loading collector assignments..." />}
      {error && <ErrorState message={error} onRetry={load} />}

      {!loading && !error && (
      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-eco-dark">Assigned pickups</h2>
          <Link to="/collector/assignments" className="text-sm font-semibold text-eco-primary hover:underline">Manage all</Link>
        </div>
        {!active.length ? (
          <p className="text-sm text-eco-muted">No active pickup assignments right now.</p>
        ) : (
          <div className="divide-y divide-eco-border/70">
            {active.map((a) => (
              <div key={a.id} className="py-3.5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-bold text-eco-dark">
                    {a.pickup?.item_name || a.pickup_request_id}{' '}
                    <span className="text-xs text-eco-muted">({a.pickup?.request_code})</span>
                  </p>
                  <p className="text-xs text-eco-muted">
                    {a.pickup?.city} · Slot {a.pickup?.preferred_time_slot} · Distance {a.distance_km ?? '—'} km
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={a.status} />
                  <Link to={`/collector/trip?assignmentId=${encodeURIComponent(a.id)}`}>
                    <Button size="sm" variant="outline">Capture Collection Proof</Button>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
      )}
    </div>
  );
}
