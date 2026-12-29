import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Image as ImageIcon, XCircle } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { QrCodeCard } from '../../components/qr/QrCodeCard';
import { ConfirmationDialog } from '../../components/ui/ConfirmationDialog';
import { Pagination } from '../../components/ui/Pagination';
import { EmptyState, ErrorState, LoadingSpinner } from '../../components/ui/States';
import { apiRequest } from '../../services/api';
import { SAMPLE_PICKUPS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type { PaginatedResponse, PickupRequestRecord } from '../../types';

const CANCELLABLE_STATUSES = ['pending', 'needs_review', 'approved', 'assigned', 'assignment_failed'];
const PAGE_SIZE = 6;

export function MyItemsPage() {
  const { isPreviewMode } = useAuth();
  const [pickups, setPickups] = useState<PickupRequestRecord[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [signedPhotos, setSignedPhotos] = useState<Record<string, string>>({});
  const [cancelTarget, setCancelTarget] = useState<PickupRequestRecord | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const loadPickups = (targetPage = page) => {
    if (isPreviewMode) {
      setPickups(SAMPLE_PICKUPS);
      setTotalRecords(SAMPLE_PICKUPS.length);
      setTotalPages(1);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    apiRequest<PaginatedResponse<PickupRequestRecord>>(
      `/pickups?paginated=true&page=${targetPage}&page_size=${PAGE_SIZE}`
    )
      .then((res) => {
        setPickups(res.items);
        setPage(res.page);
        setTotalPages(res.total_pages);
        setTotalRecords(res.total_records);
      })
      .catch((e) => setError(e?.message || 'Failed to load items.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadPickups(1);
  }, [isPreviewMode]);

  const handleViewPhoto = async (pickupId: string, kind: 'item' | 'evidence' = 'item') => {
    try {
      const res = await apiRequest<{ signed_url: string }>(
        `/files/signed-url?pickup_id=${encodeURIComponent(pickupId)}&kind=${kind}`
      );
      if (res.signed_url) {
        setSignedPhotos((prev) => ({ ...prev, [`${pickupId}:${kind}`]: res.signed_url }));
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to load private photo URL.');
    }
  };

  const confirmCancel = async () => {
    if (!cancelTarget) return;
    if (isPreviewMode) {
      setCancelTarget(null);
      return;
    }
    setCancelling(true);
    try {
      await apiRequest(`/pickups/${cancelTarget.id}/cancel`, {
        method: 'POST',
        body: JSON.stringify({ reason: 'Cancelled by customer from My Items page' }),
      });
      setCancelTarget(null);
      loadPickups(page);
    } catch (err: any) {
      setError(err?.message || 'Could not cancel pickup.');
      setCancelTarget(null);
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">My Items & QR Passports</h1>
        <p className="text-sm text-eco-muted mt-1">
          Each booked item receives a unique QR passport to verify recycling without exposing personal information.
        </p>
      </div>

      {loading && <LoadingSpinner />}
      {error && <ErrorState message={error} onRetry={() => loadPickups(page)} />}

      {!loading && !error && !pickups.length && (
        <EmptyState
          title="No e-waste passports yet"
          description="Book a pickup to generate your first QR Digital Passport."
          action={<Link to="/customer/book"><Button>Book pickup</Button></Link>}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {pickups.map((p) => {
          const qrId = p.items?.[0]?.qr_id || p.qr_id || p.request_code;
          return (
            <Card key={p.id} className="grid grid-cols-1 sm:grid-cols-12 gap-5 items-center">
              <div className="sm:col-span-5">
                <QrCodeCard qrId={qrId} itemName={p.item_name} subtitle={p.category} />
              </div>
              <div className="sm:col-span-7 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-eco-primary">{p.request_code}</span>
                  <StatusBadge status={p.status} />
                </div>
                <p className="text-sm text-eco-muted">
                  Quantity: <strong className="text-eco-dark">{p.quantity}</strong> · City:{' '}
                  <strong className="text-eco-dark">{p.city}</strong>
                </p>
                <p className="text-xs text-eco-muted">
                  Actual Weight:{' '}
                  {p.actual_measured_weight_kg
                    ? `${p.actual_measured_weight_kg} kg (${p.weight_verification_status})`
                    : 'Not weighed yet'}
                </p>
                {p.validation_notes && (
                  <p className="text-xs text-eco-muted bg-eco-bg p-2.5 rounded-[10px]">
                    {p.validation_notes}
                  </p>
                )}

                <div className="flex flex-wrap gap-2 pt-1">
                  <Link to={`/track?qr=${encodeURIComponent(qrId)}`}>
                    <Button size="sm" variant="outline">View public passport</Button>
                  </Link>
                  {p.photo_url && !isPreviewMode && (
                    <Button size="sm" variant="outline" onClick={() => handleViewPhoto(p.id, 'item')}>
                      <ImageIcon className="w-3.5 h-3.5" />
                      Item Photo
                    </Button>
                  )}
                  {p.evidence_photo_url && !isPreviewMode && (
                    <Button size="sm" variant="outline" onClick={() => handleViewPhoto(p.id, 'evidence')}>
                      <ImageIcon className="w-3.5 h-3.5" />
                      Collection Proof
                    </Button>
                  )}
                  {CANCELLABLE_STATUSES.includes(p.status) && (
                    <Button size="sm" variant="ghost" className="text-eco-danger" onClick={() => setCancelTarget(p)}>
                      <XCircle className="w-3.5 h-3.5" />
                      Cancel
                    </Button>
                  )}
                </div>

                {['assigned', 'on_the_way'].includes(p.status) && (
                  <p className="text-xs font-medium text-eco-dark bg-[#E5F7ED] border border-[#B7E4CC] rounded-[10px] p-2.5">
                    Handover verification: Your assigned collector will capture an in-app collection-proof photo with automatic GPS verification at your pickup location.
                  </p>
                )}

                {p.gps_verified && (
                  <p className="text-xs font-medium text-eco-primary bg-[#E5F7ED] border border-[#B7E4CC] rounded-[10px] p-2.5">
                    GPS + photo proof verified{p.collection_distance_meters != null ? ` (${p.collection_distance_meters}m from pickup pin)` : ''}.
                  </p>
                )}

                {signedPhotos[`${p.id}:item`] && (
                  <img
                    src={signedPhotos[`${p.id}:item`]}
                    alt={`${p.item_name} uploaded photo`}
                    className="w-full max-h-40 object-cover rounded-[12px] border border-eco-border"
                  />
                )}
                {signedPhotos[`${p.id}:evidence`] && (
                  <img
                    src={signedPhotos[`${p.id}:evidence`]}
                    alt={`${p.item_name} collection proof`}
                    className="w-full max-h-40 object-cover rounded-[12px] border border-eco-border"
                  />
                )}
              </div>
            </Card>
          );
        })}
      </div>

      <Pagination
        page={page}
        totalPages={totalPages}
        totalRecords={totalRecords}
        disabled={loading}
        onPageChange={(next) => loadPickups(next)}
      />

      <ConfirmationDialog
        open={Boolean(cancelTarget)}
        title={`Cancel ${cancelTarget?.request_code || 'pickup'}?`}
        description="This releases any assigned collector and marks the pickup request as cancelled."
        confirmLabel="Cancel pickup"
        danger
        loading={cancelling}
        onConfirm={confirmCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
