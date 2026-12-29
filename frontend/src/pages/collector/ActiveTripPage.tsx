import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CheckCircle2, KeyRound, Mail, MapPin, RefreshCw, ShieldCheck } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { ErrorState, LoadingSpinner } from '../../components/ui/States';
import { apiRequest } from '../../services/api';
import { SAMPLE_ASSIGNMENTS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import { useGeolocation } from '../../hooks/useGeolocation';
import type { AssignmentRecord } from '../../types';
import { haversineMeters } from '../../utils/geo';

type UiOtpStatus = 'not_sent' | 'sending' | 'sent' | 'failed' | 'expired' | 'locked' | 'verified';

const OTP_STATUS_LABELS: Record<UiOtpStatus, { label: string; badgeClass: string }> = {
  not_sent: { label: 'OTP Not Sent', badgeClass: 'bg-eco-bg border-eco-border text-eco-muted' },
  sending: { label: 'Sending OTP...', badgeClass: 'bg-[#FFF7E6] border-[#F0D599] text-eco-warning' },
  sent: { label: 'OTP Sent (Awaiting Verification)', badgeClass: 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' },
  failed: { label: 'Verification Failed', badgeClass: 'bg-[#FDECEC] border-[#F2B8B5] text-eco-danger' },
  expired: { label: 'OTP Expired', badgeClass: 'bg-[#FFF7E6] border-[#F0D599] text-eco-warning' },
  locked: { label: 'Attempts Exceeded — Resend Required', badgeClass: 'bg-[#FDECEC] border-[#F2B8B5] text-eco-danger' },
  verified: { label: 'OTP Verified', badgeClass: 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' },
};

export function ActiveTripPage() {
  const { isPreviewMode } = useAuth();
  const geo = useGeolocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedAssignmentId = searchParams.get('assignmentId');

  const [activeList, setActiveList] = useState<AssignmentRecord[]>([]);
  const [assignment, setAssignment] = useState<AssignmentRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [otp, setOtp] = useState('');
  const [otpUiStatus, setOtpUiStatus] = useState<UiOtpStatus>('not_sent');
  const [otpInfoMsg, setOtpInfoMsg] = useState<string | null>(null);
  const [otpErrMsg, setOtpErrMsg] = useState<string | null>(null);
  const [cooldownSeconds, setCooldownSeconds] = useState(0);
  const [verifyingOtp, setVerifyingOtp] = useState(false);

  const [measuredWeight, setMeasuredWeight] = useState('');
  const [gpsStatus, setGpsStatus] = useState<string | null>(null);
  const [completing, setCompleting] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const syncFromAssignment = (selected: AssignmentRecord | null) => {
    setAssignment(selected);
    if (!selected?.handover) {
      setOtpUiStatus('not_sent');
      setCooldownSeconds(0);
      return;
    }
    const h = selected.handover;
    if (h.otp_verified || h.otp_status === 'verified') {
      setOtpUiStatus('verified');
      setCooldownSeconds(0);
    } else if (h.otp_status === 'expired') {
      setOtpUiStatus('expired');
      setCooldownSeconds(0);
    } else if (h.otp_status === 'locked') {
      setOtpUiStatus('locked');
      setCooldownSeconds(h.resend_cooldown_remaining || 0);
    } else if (h.otp_status === 'sent') {
      setOtpUiStatus('sent');
      setCooldownSeconds(h.resend_cooldown_remaining || 0);
    } else {
      setOtpUiStatus('not_sent');
      setCooldownSeconds(0);
    }
  };

  const load = async () => {
    setLoadError(null);
    if (isPreviewMode) {
      setActiveList(SAMPLE_ASSIGNMENTS);
      syncFromAssignment(SAMPLE_ASSIGNMENTS[0] || null);
      setLoading(false);
      return;
    }
    try {
      const list = await apiRequest<AssignmentRecord[]>('/collector/assignments');
      const active = list.filter((a) => a.is_active);
      setActiveList(active);
      const matched = requestedAssignmentId
        ? active.find((a) => a.id === requestedAssignmentId) || active[0] || null
        : active[0] || null;
      syncFromAssignment(matched);
    } catch (err: any) {
      setLoadError(err?.message || 'Unable to load active trip details.');
      setAssignment(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode, requestedAssignmentId]);

  useEffect(() => {
    if (cooldownSeconds <= 0) return;
    const timer = window.setInterval(() => {
      setCooldownSeconds((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldownSeconds]);

  const handleSendOtp = async () => {
    if (!assignment || otpUiStatus === 'sending' || cooldownSeconds > 0) return;
    setOtpErrMsg(null);
    setOtpInfoMsg(null);
    setError(null);
    setMsg(null);

    if (isPreviewMode) {
      setOtpUiStatus('sending');
      setTimeout(() => {
        setOtpUiStatus('sent');
        setCooldownSeconds(60);
        setOtpInfoMsg('Sample Preview: In live mode, a 6-digit OTP email is sent to the customer only via configured SMTP/Resend.');
      }, 150);
      return;
    }

    setOtpUiStatus('sending');
    try {
      const res = await apiRequest<{
        otp_status: string;
        recipient_masked?: string;
        cooldown_seconds?: number;
        delivery_note?: string;
      }>(`/assignments/${assignment.id}/send-otp`, {
        method: 'POST',
      });
      setOtpUiStatus('sent');
      setCooldownSeconds(res.cooldown_seconds || 60);
      setOtpInfoMsg(
        res.delivery_note ||
          `OTP emailed to customer (${res.recipient_masked || 'registered email'}). Ask the customer for the 6-digit code.`
      );
      await load();
    } catch (err: any) {
      setOtpErrMsg(err?.message || 'Could not send customer OTP email.');
      await load();
    }
  };

  const handleVerifyOtp = async () => {
    if (!assignment || verifyingOtp) return;
    setOtpErrMsg(null);
    setOtpInfoMsg(null);
    setError(null);
    setMsg(null);

    if (otp.trim().length !== 6) {
      setOtpUiStatus('failed');
      setOtpErrMsg('Enter the 6-digit OTP shared by the customer.');
      return;
    }

    if (isPreviewMode) {
      setOtpUiStatus('verified');
      setOtpInfoMsg('Sample Preview: OTP verified locally. Live verification checks salted SHA-256 hash in PostgreSQL.');
      return;
    }

    setVerifyingOtp(true);
    try {
      await apiRequest(`/assignments/${assignment.id}/verify-otp`, {
        method: 'POST',
        body: JSON.stringify({ otp: otp.trim(), customer_confirmed: true }),
      });
      setOtpUiStatus('verified');
      setOtp('');
      setOtpInfoMsg('Customer Email OTP verified! You can now record optional measured weight and complete handover.');
      await load();
    } catch (err: any) {
      const message = err?.message || 'OTP verification failed.';
      setOtpErrMsg(message);
      if (message.toLowerCase().includes('expired')) {
        setOtpUiStatus('expired');
      } else if (message.toLowerCase().includes('maximum')) {
        setOtpUiStatus('locked');
      } else {
        setOtpUiStatus('failed');
      }
      await load();
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleVerifyArrival = async () => {
    if (!assignment?.pickup) return;
    setError(null);
    setMsg(null);
    try {
      const coords = await geo.requestLocation();
      const dist = haversineMeters(
        coords.latitude,
        coords.longitude,
        assignment.pickup.latitude,
        assignment.pickup.longitude
      );
      setGpsStatus(`Distance: ${dist.toFixed(1)}m · Accuracy: ±${coords.accuracy.toFixed(0)}m`);
      if (isPreviewMode) {
        setMsg(`Sample Preview: GPS captured (${dist.toFixed(1)}m from pickup pin). Live geofence enforced server-side.`);
        return;
      }
      await apiRequest(`/assignments/${assignment.id}/arrived`, {
        method: 'POST',
        body: JSON.stringify({
          latitude: coords.latitude,
          longitude: coords.longitude,
          accuracy_meters: coords.accuracy,
        }),
      });
      setMsg('GPS geofence arrival verified independently.');
      await load();
    } catch (err: any) {
      setError(err?.message || 'Unable to verify GPS arrival.');
    }
  };

  const handleComplete = async () => {
    if (!assignment || completing) return;
    setError(null);
    setMsg(null);
    if (isPreviewMode) {
      setMsg('Sample Preview: Handover completion saves verified OTP + weight to PostgreSQL.');
      return;
    }
    setCompleting(true);
    try {
      await apiRequest(`/assignments/${assignment.id}/complete`, {
        method: 'POST',
        body: JSON.stringify({
          collector_confirmed: true,
          customer_confirmed: true,
          actual_measured_weight_kg: measuredWeight ? Number(measuredWeight) : undefined,
        }),
      });
      setMsg('Handover completed! Pickup marked Collected and queued for authorized recycler.');
      setMeasuredWeight('');
      await load();
    } catch (err: any) {
      setError(err?.message || 'Handover completion failed.');
    } finally {
      setCompleting(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading active trip..." />;
  }

  if (loadError) {
    return <ErrorState message={loadError} onRetry={load} />;
  }

  if (!assignment || !assignment.pickup) {
    return (
      <Card>
        <h1 className="text-xl font-bold text-eco-dark">Active Trip</h1>
        <p className="text-sm text-eco-muted mt-2">You have no active trip right now.</p>
      </Card>
    );
  }

  const otpBadge = OTP_STATUS_LABELS[otpUiStatus] || OTP_STATUS_LABELS.not_sent;
  const otpVerified = Boolean(assignment.handover?.otp_verified || otpUiStatus === 'verified');
  const canVerifyCode =
    !otpVerified &&
    otp.trim().length === 6 &&
    otpUiStatus !== 'not_sent' &&
    otpUiStatus !== 'sending' &&
    otpUiStatus !== 'expired' &&
    otpUiStatus !== 'locked';
  const sendButtonLabel =
    otpUiStatus === 'sending'
      ? 'Sending OTP...'
      : otpUiStatus === 'not_sent'
      ? 'Send OTP'
      : cooldownSeconds > 0
      ? `Resend OTP (${cooldownSeconds}s)`
      : 'Resend OTP';

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Active Trip & Customer OTP</h1>
          <p className="text-sm text-eco-muted">
            Click Send OTP to email the customer a 6-digit handover code, verify the code they share, and complete handover. GPS geofence check is tracked separately.
          </p>
        </div>
        <StatusBadge status={assignment.status} />
      </div>

      {activeList.length > 1 && (
        <Card padding="compact" className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-xs font-bold text-eco-dark">Active assignment:</span>
          <select
            aria-label="Select active pickup"
            value={assignment.id}
            onChange={(e) => setSearchParams({ assignmentId: e.target.value })}
            className="h-9 px-3 rounded-[10px] border border-eco-border text-xs font-semibold bg-white"
          >
            {activeList.map((item) => (
              <option key={item.id} value={item.id}>
                {item.pickup?.request_code} — {item.pickup?.item_name}
              </option>
            ))}
          </select>
        </Card>
      )}

      {error && <div className="p-3.5 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-sm text-eco-danger font-medium" role="alert">{error}</div>}
      {msg && <div className="p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm text-eco-primary font-semibold" role="status">{msg}</div>}

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">{assignment.pickup.item_name}</h2>
        <p className="text-sm text-eco-muted">
          {assignment.pickup.request_code} · {assignment.pickup.address_line}, {assignment.pickup.city}
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-semibold">
          <div className={`p-3 rounded-[12px] border ${otpVerified ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            1. Email OTP: {otpVerified ? 'VERIFIED' : otpBadge.label}
          </div>
          <div className={`p-3 rounded-[12px] border ${assignment.handover?.gps_verified ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            2. GPS Geofence (Optional): {assignment.handover?.gps_verified ? 'YES' : 'Not recorded'}
          </div>
          <div className={`p-3 rounded-[12px] border ${assignment.status === 'completed' ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            3. Handover: {assignment.status === 'completed' ? 'Completed' : 'Pending'}
          </div>
        </div>
      </Card>

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-eco-primary" /> Step 1: Send & Verify Customer Email OTP
          </h3>
          <span className={`text-xs font-bold px-3 py-1 rounded-full border ${otpBadge.badgeClass}`}>
            {otpBadge.label}
          </span>
        </div>

        <p className="text-xs text-eco-muted">
          Target customer email: <strong className="text-eco-dark">{assignment.handover?.customer_email_masked || 'Registered customer email'}</strong>. Only the assigned collector can initiate and verify OTP.
        </p>

        {otpErrMsg && (
          <div className="p-3 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-xs font-medium text-eco-danger" role="alert">
            {otpErrMsg}
          </div>
        )}
        {otpInfoMsg && (
          <div className="p-3 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-xs font-semibold text-eco-primary" role="status">
            {otpInfoMsg}
          </div>
        )}

        {!otpVerified && (
          <>
            <div className="flex flex-wrap gap-3 items-center">
              <Button
                type="button"
                variant={otpUiStatus === 'not_sent' ? 'primary' : 'outline'}
                loading={otpUiStatus === 'sending'}
                disabled={otpUiStatus === 'sending' || cooldownSeconds > 0}
                onClick={handleSendOtp}
              >
                {otpUiStatus === 'not_sent' ? <Mail className="w-4 h-4" /> : <RefreshCw className="w-4 h-4" />}
                {sendButtonLabel}
              </Button>
              {cooldownSeconds > 0 && otpUiStatus === 'sent' && (
                <span className="text-xs text-eco-muted">
                  Cooldown prevents duplicate OTP emails.
                </span>
              )}
            </div>

            <div className="flex flex-col sm:flex-row gap-3 items-end pt-1">
              <div className="flex-1 w-full">
                <Input
                  label="Enter 6-digit OTP from customer"
                  value={otp}
                  maxLength={6}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                  placeholder="000000"
                />
              </div>
              <Button onClick={handleVerifyOtp} loading={verifyingOtp} disabled={!canVerifyCode || verifyingOtp}>
                Verify OTP
              </Button>
            </div>
          </>
        )}
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <MapPin className="w-4 h-4 text-eco-primary" /> Step 2: Optional GPS Geofence Verification
        </h3>
        <p className="text-xs text-eco-muted">
          GPS arrival verification is checked independently of Email OTP and never triggers or blocks OTP delivery.
        </p>
        {gpsStatus && <p className="text-xs font-semibold text-eco-dark">{gpsStatus}</p>}
        <Button onClick={handleVerifyArrival} loading={geo.loading} variant="secondary">
          Share GPS & verify arrival
        </Button>
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-eco-primary" /> Step 3: Record Actual Weight (Optional) & Complete Handover
        </h3>
        <Input
          label="Actual measured weight in kg (optional, if scale available)"
          type="number"
          step="0.01"
          min="0.01"
          value={measuredWeight}
          onChange={(e) => setMeasuredWeight(e.target.value)}
          helperText="Stored as unverified until confirmed by the authorized recycler."
        />
        <Button onClick={handleComplete} loading={completing} disabled={!otpVerified || completing}>
          <CheckCircle2 className="w-4 h-4" />
          Complete Handover & Mark Collected
        </Button>
      </Card>
    </div>
  );
}
