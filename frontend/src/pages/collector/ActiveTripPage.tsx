import { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, MapPin, ShieldCheck } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { apiRequest } from '../../services/api';
import { SAMPLE_ASSIGNMENTS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import { useGeolocation } from '../../hooks/useGeolocation';
import type { AssignmentRecord } from '../../types';
import { haversineMeters } from '../../utils/geo';

export function ActiveTripPage() {
  const { isPreviewMode } = useAuth();
  const geo = useGeolocation();
  const [assignment, setAssignment] = useState<AssignmentRecord | null>(null);
  const [otp, setOtp] = useState('');
  const [measuredWeight, setMeasuredWeight] = useState('');
  const [gpsStatus, setGpsStatus] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (isPreviewMode) {
      setAssignment(SAMPLE_ASSIGNMENTS[0]);
      return;
    }
    try {
      const list = await apiRequest<AssignmentRecord[]>('/collector/assignments');
      const active = list.find((a) => a.is_active) || null;
      setAssignment(active);
    } catch {
      setAssignment(null);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode]);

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
      setMsg('Arrival verified inside geofence! Now ask customer for the 6-digit OTP.');
      await load();
    } catch (err: any) {
      setError(err?.message || 'Unable to verify GPS arrival.');
    }
  };

  const handleVerifyOtp = async () => {
    if (!assignment?.handover?.id) {
      setError('Verify GPS arrival first so handover verification starts.');
      return;
    }
    setError(null);
    setMsg(null);
    if (isPreviewMode) {
      setMsg('Sample Preview: OTP format validated locally. Live verification uses salted SHA-256 hash on FastAPI.');
      return;
    }
    try {
      await apiRequest(`/handovers/${assignment.handover.id}/verify-otp`, {
        method: 'POST',
        body: JSON.stringify({ otp: otp.trim(), customer_confirmed: true }),
      });
      setMsg('OTP verified! You may now record optional actual measured weight and complete handover.');
      await load();
    } catch (err: any) {
      setError(err?.message || 'OTP verification failed.');
    }
  };

  const handleComplete = async () => {
    if (!assignment) return;
    setError(null);
    setMsg(null);
    if (isPreviewMode) {
      setMsg('Sample Preview: Handover completion requires live GPS + OTP + dual confirmation.');
      return;
    }
    try {
      await apiRequest(`/assignments/${assignment.id}/complete`, {
        method: 'POST',
        body: JSON.stringify({
          collector_confirmed: true,
          customer_confirmed: true,
          actual_measured_weight_kg: measuredWeight ? Number(measuredWeight) : undefined,
        }),
      });
      setMsg('Pickup marked as Collected! GPS tracking stopped.');
      await load();
    } catch (err: any) {
      setError(err?.message || 'Handover completion failed.');
    }
  };

  if (!assignment || !assignment.pickup) {
    return (
      <Card>
        <h1 className="text-xl font-bold text-eco-dark">Active Trip</h1>
        <p className="text-sm text-eco-muted mt-2">You have no active trip right now.</p>
      </Card>
    );
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Active Trip & Handover</h1>
          <p className="text-sm text-eco-muted">
            GPS + OTP + Mutual Confirmation are ALL required before marking a pickup Collected.
          </p>
        </div>
        <StatusBadge status={assignment.status} />
      </div>

      {error && <div className="p-3.5 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-sm text-eco-danger font-medium">{error}</div>}
      {msg && <div className="p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm text-eco-primary font-semibold">{msg}</div>}

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">{assignment.pickup.item_name}</h2>
        <p className="text-sm text-eco-muted">
          {assignment.pickup.request_code} · {assignment.pickup.address_line}, {assignment.pickup.city}
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-semibold">
          <div className={`p-3 rounded-[12px] border ${assignment.handover?.gps_verified ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            1. GPS Verified: {assignment.handover?.gps_verified ? 'YES' : 'Pending'}
          </div>
          <div className={`p-3 rounded-[12px] border ${assignment.handover?.otp_verified ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            2. OTP Verified: {assignment.handover?.otp_verified ? 'YES' : 'Pending'}
          </div>
          <div className={`p-3 rounded-[12px] border ${assignment.status === 'completed' ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            3. Confirmed: {assignment.status === 'completed' ? 'YES' : 'Pending'}
          </div>
        </div>
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <MapPin className="w-4 h-4 text-eco-primary" /> Step 1: Verify Geofence Arrival
        </h3>
        {gpsStatus && <p className="text-xs font-semibold text-eco-dark">{gpsStatus}</p>}
        <Button onClick={handleVerifyArrival} loading={geo.loading} variant="secondary">
          Share GPS & verify arrival
        </Button>
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-eco-primary" /> Step 2: Verify Customer OTP
        </h3>
        <div className="flex flex-col sm:flex-row gap-3 items-end">
          <div className="flex-1 w-full">
            <Input
              label="6-digit customer OTP"
              value={otp}
              maxLength={6}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
              placeholder="000000"
            />
          </div>
          <Button onClick={handleVerifyOtp} disabled={otp.length !== 6}>Verify OTP</Button>
        </div>
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-eco-primary" /> Step 3: Record Actual Weight (Optional) & Complete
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
        <Button onClick={handleComplete}>
          <CheckCircle2 className="w-4 h-4" />
          Confirm mutual handover & complete
        </Button>
      </Card>
    </div>
  );
}
