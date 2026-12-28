import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Lock, QrCode, Search, ShieldCheck } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Input } from '../../components/ui/Input';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { JourneyTimeline, Timeline } from '../../components/ui/Timeline';
import { QrCodeCard } from '../../components/qr/QrCodeCard';
import { ErrorState, LoadingSpinner } from '../../components/ui/States';
import { IS_PREVIEW_ALLOWED } from '../../hooks/useAuth';
import { apiRequest } from '../../services/api';
import { SAMPLE_PASSPORT } from '../../services/samplePreviewData';
import type { PublicPassport } from '../../types';
import { formatDateTime } from '../../utils/geo';

export function TrackPassportPage() {
  const [params] = useSearchParams();
  const [qrInput, setQrInput] = useState(params.get('qr') || '');
  const [passport, setPassport] = useState<PublicPassport | null>(null);
  const [isSample, setIsSample] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const lookup = async (code: string) => {
    const cleaned = code.trim().toUpperCase();
    if (!cleaned) return;
    setLoading(true);
    setError(null);
    setIsSample(false);
    try {
      const data = await apiRequest<PublicPassport>(`/passports/${encodeURIComponent(cleaned)}`);
      setPassport(data);
    } catch (err: any) {
      setPassport(null);
      setError(err?.message || 'Passport ID not found.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const q = params.get('qr');
    if (q) lookup(q);
  }, [params]);

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-12 space-y-8">
      <div className="text-center max-w-2xl mx-auto space-y-3">
        <span className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-eco-lime/40 text-eco-dark text-xs font-bold">
          <QrCode className="w-4 h-4" />
          Public E-Waste Digital Passport
        </span>
        <h1 className="text-3xl sm:text-4xl font-extrabold text-eco-dark">Track any e-waste item</h1>
        <p className="text-sm text-eco-muted">
          Enter a passport QR identifier to verify its chain of custody and recycler certificate status.
          Personal customer details are always redacted.
        </p>
      </div>

      <Card>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            lookup(qrInput);
          }}
          className="flex flex-col sm:flex-row gap-3 items-end"
        >
          <div className="flex-1 w-full">
            <Input
              label="QR Passport Identifier"
              value={qrInput}
              onChange={(e) => setQrInput(e.target.value)}
              placeholder="e.g. ETP-DEMO331C8D"
            />
          </div>
          <Button type="submit" loading={loading}>
            <Search className="w-4 h-4" />
            Track passport
          </Button>
          {IS_PREVIEW_ALLOWED && (
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setQrInput(SAMPLE_PASSPORT.qr_id);
                setPassport(SAMPLE_PASSPORT);
                setIsSample(true);
                setError(null);
              }}
            >
              View sample passport
            </Button>
          )}
        </form>
      </Card>

      {loading && <LoadingSpinner label="Fetching passport..." />}
      {error && <ErrorState message={error} />}

      {passport && (
        <div className="space-y-6">
          {isSample && (
            <div className="px-4 py-2.5 rounded-[12px] bg-[#FFF7E6] border border-[#F0D599] text-xs font-semibold text-eco-warning">
              Showing Sample Preview Passport (demonstration record — not live database data).
            </div>
          )}

          <Card className="space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <p className="text-xs font-bold uppercase tracking-wider text-eco-primary">
                  {passport.qr_id} {passport.request_code ? `· ${passport.request_code}` : ''}
                </p>
                <h2 className="text-2xl font-extrabold text-eco-dark">{passport.item_name}</h2>
                <p className="text-sm text-eco-muted">
                  {passport.category} · Qty {passport.quantity} · {passport.city || '—'}
                </p>
              </div>
              <StatusBadge status={passport.current_status} />
            </div>

            <JourneyTimeline currentStatus={passport.current_status} />
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <QrCodeCard
              qrId={passport.qr_id}
              itemName={passport.item_name}
              subtitle={passport.category}
            />

            <Card className="lg:col-span-2 space-y-5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div className="p-3.5 rounded-[12px] bg-eco-bg">
                  <p className="text-xs text-eco-muted">Authorized Recycler</p>
                  <p className="font-bold text-eco-dark mt-0.5">
                    {passport.recycler?.facility_name || 'Pending assignment'}
                  </p>
                </div>
                <div className="p-3.5 rounded-[12px] bg-eco-bg">
                  <p className="text-xs text-eco-muted">Actual Measured Weight</p>
                  <p className="font-bold text-eco-dark mt-0.5">
                    {passport.actual_weight_kg ? `${passport.actual_weight_kg} kg` : 'Not weighed yet'}{' '}
                    {passport.actual_weight_kg && (
                      <span className="text-xs font-semibold text-eco-primary">
                        ({passport.weight_verified ? 'Verified' : 'Unverified'})
                      </span>
                    )}
                  </p>
                </div>
                <div className="p-3.5 rounded-[12px] bg-eco-bg">
                  <p className="text-xs text-eco-muted">Certificate Status</p>
                  <div className="mt-1">
                    <StatusBadge status={passport.certificate_status} />
                  </div>
                </div>
                <div className="p-3.5 rounded-[12px] bg-eco-bg">
                  <p className="text-xs text-eco-muted">Processed At</p>
                  <p className="font-bold text-eco-dark mt-0.5">
                    {formatDateTime(passport.processed_at)}
                  </p>
                </div>
              </div>

              {passport.verified_certificate && (
                <div className="p-4 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] flex items-start gap-3">
                  <ShieldCheck className="w-5 h-5 text-eco-primary shrink-0 mt-0.5" />
                  <div className="text-xs space-y-0.5">
                    <p className="font-bold text-eco-dark">
                      Verified Certificate: {passport.verified_certificate.certificate_number}
                    </p>
                    <p className="text-eco-muted">
                      Method: {passport.verified_certificate.processing_method} · Verified{' '}
                      {formatDateTime(passport.verified_certificate.verified_at)}
                    </p>
                  </div>
                </div>
              )}

              <div>
                <h3 className="text-sm font-bold text-eco-dark mb-3">Verified Chain-of-Custody Log</h3>
                <Timeline events={passport.timeline} />
              </div>

              <div className="flex items-start gap-2 text-xs text-eco-muted pt-3 border-t border-eco-border">
                <Lock className="w-4 h-4 shrink-0 mt-0.5 text-eco-primary" />
                <span>
                  {passport.privacy_notice ||
                    'Customer address, phone number, and private personal data are never exposed publicly.'}
                </span>
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
