import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink, KeyRound, Navigation } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { apiRequest } from '../../services/api';
import { SAMPLE_ASSIGNMENTS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type { AssignmentRecord } from '../../types';
import { buildGoogleMapsLink } from '../../utils/geo';

export function AssignedPickupsPage({ historyOnly = false }: { historyOnly?: boolean }) {
  const { isPreviewMode } = useAuth();
  const [list, setList] = useState<AssignmentRecord[]>([]);
  const [feedback, setFeedback] = useState<string | null>(null);

  const load = async () => {
    if (isPreviewMode) {
      setList(historyOnly ? [] : SAMPLE_ASSIGNMENTS);
      return;
    }
    try {
      const data = await apiRequest<AssignmentRecord[]>('/collector/assignments');
      setList(historyOnly ? data.filter((a) => !a.is_active) : data.filter((a) => a.is_active));
    } catch {
      setList([]);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode, historyOnly]);

  const act = async (id: string, action: 'accept' | 'reject' | 'start-trip') => {
    setFeedback(null);
    if (isPreviewMode) {
      setFeedback(`Sample Preview Mode: '${action}' validated locally.`);
      return;
    }
    try {
      await apiRequest(`/assignments/${id}/${action}`, {
        method: 'POST',
        body: action === 'reject' ? JSON.stringify({ reason: 'Unavailable for this slot' }) : undefined,
      });
      setFeedback(`Action '${action}' succeeded.`);
      await load();
    } catch (err: any) {
      setFeedback(err?.message || `Failed to ${action}.`);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">
        {historyOnly ? 'Pickup History' : 'Assigned Pickups'}
      </h1>
      {feedback && (
        <div className="p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm font-semibold text-eco-primary">
          {feedback}
        </div>
      )}

      {!list.length ? (
        <Card>
          <p className="text-sm text-eco-muted">
            {historyOnly ? 'No completed pickups yet.' : 'No active assigned pickups.'}
          </p>
        </Card>
      ) : (
        <div className="space-y-4">
          {list.map((a) => (
            <Card key={a.id} className="space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-bold text-eco-primary">{a.pickup?.request_code}</p>
                  <h2 className="text-lg font-bold text-eco-dark">{a.pickup?.item_name}</h2>
                  <p className="text-sm text-eco-muted">
                    {a.pickup?.address_line}, {a.pickup?.city} · Slot {a.pickup?.preferred_time_slot}
                  </p>
                  {a.assignment_reason && (
                    <p className="text-xs text-eco-muted mt-1">{a.assignment_reason}</p>
                  )}
                </div>
                <StatusBadge status={a.status} />
              </div>

              {!historyOnly && (
                <div className="flex flex-wrap gap-2.5 pt-2">
                  {a.status === 'offered' && (
                    <>
                      <Button size="sm" onClick={() => act(a.id, 'accept')}>Accept</Button>
                      <Button size="sm" variant="outline" onClick={() => act(a.id, 'reject')}>
                        Reject & Reassign
                      </Button>
                    </>
                  )}
                  {(a.status === 'accepted' || a.status === 'offered') && (
                    <Button size="sm" variant="secondary" onClick={() => act(a.id, 'start-trip')}>
                      <Navigation className="w-3.5 h-3.5" />
                      Start trip
                    </Button>
                  )}
                  <Link to={`/collector/trip?assignmentId=${encodeURIComponent(a.id)}`}>
                    <Button size="sm">
                      <KeyRound className="w-3.5 h-3.5" />
                      Verify Customer / OTP
                    </Button>
                  </Link>
                  {a.pickup && (
                    <a
                      href={a.navigation_url || buildGoogleMapsLink(a.pickup.latitude, a.pickup.longitude)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 px-4 h-9 rounded-full border border-eco-border text-sm font-semibold text-eco-dark hover:bg-eco-bg"
                    >
                      Google Maps
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
