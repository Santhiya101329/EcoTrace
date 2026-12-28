import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Leaf, PackageCheck, PackagePlus, Truck, ClipboardList } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { StatCard } from '../../components/ui/StatCard';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { JourneyTimeline } from '../../components/ui/Timeline';
import { EmptyState, ErrorState, LoadingSpinner } from '../../components/ui/States';
import { apiRequest } from '../../services/api';
import { SAMPLE_IMPACT, SAMPLE_PICKUPS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type { ImpactDashboardData, PickupRequestRecord } from '../../types';
import { formatDate } from '../../utils/geo';

export function CustomerDashboard() {
  const { isPreviewMode } = useAuth();
  const [pickups, setPickups] = useState<PickupRequestRecord[]>([]);
  const [impact, setImpact] = useState<ImpactDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    if (isPreviewMode) {
      setPickups(SAMPLE_PICKUPS);
      setImpact(SAMPLE_IMPACT);
      setLoading(false);
      return;
    }
    try {
      const [data, impactData] = await Promise.all([
        apiRequest<PickupRequestRecord[]>('/pickups'),
        apiRequest<ImpactDashboardData>('/dashboard/impact').catch(() => null),
      ]);
      setPickups(data);
      setImpact(impactData);
    } catch (err: any) {
      setError(err?.message || 'Could not load your pickup requests.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode]);

  const activeCount = pickups.filter((p) =>
    ['pending', 'needs_review', 'approved', 'assigned', 'on_the_way'].includes(p.status)
  ).length;
  const collectedCount = pickups.filter((p) =>
    ['collected', 'received', 'processed'].includes(p.status)
  ).length;
  const processedCount = pickups.filter((p) => p.status === 'processed').length;
  const latest = pickups[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Customer Dashboard</h1>
          <p className="text-sm text-eco-muted">
            Track your e-waste pickups from booking to verified recycling certificate.
          </p>
        </div>
        <Link to="/customer/book">
          <Button>
            <PackagePlus className="w-4 h-4" />
            Book a pickup
          </Button>
        </Link>
      </div>

      {loading && <LoadingSpinner label="Loading your pickups..." />}
      {error && <ErrorState message={error} onRetry={load} />}

      {!loading && !error && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <StatCard
              title="Total requests"
              value={pickups.length}
              icon={<ClipboardList className="w-5 h-5" />}
            />
            <StatCard
              title="Active pickups"
              value={activeCount}
              accent="warning"
              icon={<Truck className="w-5 h-5" />}
            />
            <StatCard
              title="Collected items"
              value={collectedCount}
              icon={<PackageCheck className="w-5 h-5" />}
            />
            <StatCard
              title="Processed & verified"
              value={processedCount}
              accent="green"
              icon={<CheckCircle2 className="w-5 h-5" />}
            />
          </div>

          {latest ? (
            <Card className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-eco-primary">
                    Latest Request · {latest.request_code}
                  </p>
                  <h2 className="text-xl font-bold text-eco-dark mt-0.5">{latest.item_name}</h2>
                  <p className="text-sm text-eco-muted">
                    {latest.category} · Qty {latest.quantity} · {formatDate(latest.preferred_date)} ({latest.preferred_time_slot})
                  </p>
                </div>
                <StatusBadge status={latest.status} />
              </div>
              <JourneyTimeline currentStatus={latest.status} />
            </Card>
          ) : (
            <EmptyState
              title="No pickup requests yet"
              description="Book your first responsible e-waste pickup to receive a QR digital passport."
              action={
                <Link to="/customer/book">
                  <Button>Book your first pickup</Button>
                </Link>
              }
            />
          )}

          {pickups.length > 0 && (
            <Card className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-bold text-eco-dark">Recent activity</h2>
                <Link to="/customer/items" className="text-sm font-semibold text-eco-primary hover:underline">
                  View all passports
                </Link>
              </div>
              <div className="divide-y divide-eco-border/70">
                {pickups.slice(0, 6).map((p) => (
                  <div key={p.id} className="py-3.5 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-bold text-eco-dark">
                        {p.item_name}{' '}
                        <span className="text-xs font-semibold text-eco-muted">({p.request_code})</span>
                      </p>
                      <p className="text-xs text-eco-muted">
                        {p.category} · Qty {p.quantity} · {p.city} · {formatDate(p.preferred_date)}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge status={p.status} />
                      {(p.qr_id || p.items?.[0]?.qr_id) && (
                        <Link
                          to={`/track?qr=${encodeURIComponent(p.qr_id || p.items?.[0]?.qr_id || '')}`}
                          className="text-xs font-bold text-eco-primary hover:underline"
                        >
                          Passport
                        </Link>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {impact && (
            <Card className="bg-eco-dark text-white border-eco-dark space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-eco-lime font-bold text-sm">
                  <Leaf className="w-4 h-4" />
                  Your Verified Environmental Impact
                </div>
                <span className="text-xs text-white/70">
                  {impact.verified_certificates} verified certificate(s)
                </span>
              </div>
              {impact.has_completed_pickups === false || impact.total_collected_items === 0 ? (
                <div className="p-4 rounded-[12px] bg-white/5 border border-white/10 text-sm text-white/80">
                  No completed pickups yet. Your verified item counts, measured weight, and estimated CO2
                  savings will appear here automatically once your first handover is completed.
                </div>
              ) : (
                <>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    <div>
                      <p className="text-xs text-white/70">Collected Items</p>
                      <p className="text-2xl font-extrabold">{impact.total_collected_items}</p>
                    </div>
                    <div>
                      <p className="text-xs text-white/70">Processed & Verified</p>
                      <p className="text-2xl font-extrabold text-eco-lime">{impact.verified_processed_items}</p>
                    </div>
                    <div>
                      <p className="text-xs text-white/70">Verified Weight</p>
                      <p className="text-2xl font-extrabold">{impact.verified_actual_weight_kg} kg</p>
                    </div>
                    <div>
                      <p className="text-xs text-white/70">Est. CO2 Avoided</p>
                      <p className="text-2xl font-extrabold">{impact.estimated_co2_avoided_kg} kg</p>
                    </div>
                  </div>
                  <p className="text-[11px] text-white/65">{impact.impact_estimate_note}</p>
                </>
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
}
