import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Camera, CheckCircle2, MapPin, ShieldCheck } from 'lucide-react';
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

interface CapturedGps {
  latitude: number;
  longitude: number;
  accuracy: number;
  distanceMeters: number;
}

export function ActiveTripPage() {
  const { isPreviewMode } = useAuth();
  const geo = useGeolocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedAssignmentId = searchParams.get('assignmentId');

  const [activeList, setActiveList] = useState<AssignmentRecord[]>([]);
  const [assignment, setAssignment] = useState<AssignmentRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [proofFile, setProofFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [capturedGps, setCapturedGps] = useState<CapturedGps | null>(null);
  const [capturingGps, setCapturingGps] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);

  const [measuredWeight, setMeasuredWeight] = useState('');
  const [completing, setCompleting] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const load = async () => {
    setLoadError(null);
    if (isPreviewMode) {
      setActiveList(SAMPLE_ASSIGNMENTS);
      setAssignment(SAMPLE_ASSIGNMENTS[0] || null);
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
      setAssignment(matched);
    } catch (err: any) {
      setLoadError(err?.message || 'Unable to load active pickup details.');
      setAssignment(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode, requestedAssignmentId]);

  const captureAutoGpsForPhoto = async () => {
    if (!assignment?.pickup) return;
    setCapturingGps(true);
    setGpsError(null);
    try {
      const coords = await geo.requestLocation();
      const dist = haversineMeters(
        coords.latitude,
        coords.longitude,
        assignment.pickup.latitude,
        assignment.pickup.longitude
      );
      setCapturedGps({
        latitude: coords.latitude,
        longitude: coords.longitude,
        accuracy: coords.accuracy,
        distanceMeters: dist,
      });
    } catch (err: any) {
      setCapturedGps(null);
      setGpsError(
        err?.message ||
          'Automatic GPS capture failed during photo capture. Allow location access and re-capture your collection photo.'
      );
    } finally {
      setCapturingGps(false);
    }
  };

  const handlePhotoCaptured = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setMsg(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setProofFile(file);
    setPreviewUrl(typeof URL.createObjectURL === 'function' ? URL.createObjectURL(file) : null);
    await captureAutoGpsForPhoto();
  };

  const handleCompleteCollection = async () => {
    if (!assignment || !proofFile || completing) return;
    if (!capturedGps) {
      setError('Automatic GPS coordinates must be captured with the collection-proof photo before submission.');
      return;
    }
    setError(null);
    setMsg(null);

    if (isPreviewMode) {
      setMsg('E-waste collection completed successfully');
      return;
    }

    setCompleting(true);
    try {
      const formData = new FormData();
      formData.append('file', proofFile);
      formData.append('latitude', String(capturedGps.latitude));
      formData.append('longitude', String(capturedGps.longitude));
      formData.append('accuracy_meters', String(capturedGps.accuracy));
      if (measuredWeight.trim()) {
        formData.append('actual_measured_weight_kg', String(Number(measuredWeight)));
      }

      const res = await apiRequest<{ message?: string }>(`/assignments/${assignment.id}/collect-proof`, {
        method: 'POST',
        body: formData,
      });

      setMsg(res.message || 'E-waste collection completed successfully');
      setProofFile(null);
      setCapturedGps(null);
      setMeasuredWeight('');
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        setPreviewUrl(null);
      }
      await load();
    } catch (err: any) {
      setError(err?.message || 'Collection proof validation failed.');
    } finally {
      setCompleting(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading active collection..." />;
  }

  if (loadError) {
    return <ErrorState message={loadError} onRetry={load} />;
  }

  if (!assignment || !assignment.pickup) {
    return (
      <div className="max-w-3xl space-y-4">
        {msg && (
          <div className="p-4 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm text-eco-primary font-bold" role="status">
            {msg}
          </div>
        )}
        <Card>
          <h1 className="text-xl font-bold text-eco-dark">Collection Proof</h1>
          <p className="text-sm text-eco-muted mt-2">You have no active assigned pickup right now.</p>
        </Card>
      </div>
    );
  }

  const withinGeofencePreview =
    capturedGps !== null && capturedGps.distanceMeters <= 150 && capturedGps.accuracy <= 100;

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">In-App Collection Proof & GPS Validation</h1>
          <p className="text-sm text-eco-muted">
            Capture an in-app photo of the collected e-waste. Your GPS coordinates are captured automatically and verified against the customer pickup pin before completing collection.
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
            onChange={(e) => {
              setProofFile(null);
              setCapturedGps(null);
              setGpsError(null);
              setSearchParams({ assignmentId: e.target.value });
            }}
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

      {error && (
        <div className="p-3.5 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-sm text-eco-danger font-medium" role="alert">
          {error}
        </div>
      )}
      {msg && (
        <div className="p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm text-eco-primary font-bold" role="status">
          {msg}
        </div>
      )}

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">{assignment.pickup.item_name}</h2>
        <p className="text-sm text-eco-muted">
          {assignment.pickup.request_code} · {assignment.pickup.address_line}, {assignment.pickup.city}
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-semibold">
          <div className={`p-3 rounded-[12px] border ${proofFile ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            1. Collection Photo: {proofFile ? 'Captured' : 'Required'}
          </div>
          <div className={`p-3 rounded-[12px] border ${withinGeofencePreview ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : capturedGps ? 'bg-[#FFF7E6] border-[#F0D599] text-eco-warning' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            2. Auto GPS Check:{' '}
            {capturingGps
              ? 'Capturing...'
              : capturedGps
              ? `${capturedGps.distanceMeters.toFixed(1)}m (±${capturedGps.accuracy.toFixed(0)}m)`
              : 'Auto-captured with photo'}
          </div>
          <div className={`p-3 rounded-[12px] border ${assignment.status === 'completed' ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary' : 'bg-eco-bg border-eco-border text-eco-muted'}`}>
            3. Status: {assignment.status === 'completed' ? 'Collected' : 'Pending Completion'}
          </div>
        </div>
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <Camera className="w-4 h-4 text-eco-primary" /> Step 1: Capture Collection-Proof Photo (Auto-GPS)
        </h3>
        <p className="text-xs text-eco-muted">
          Taking the photo automatically captures your live GPS location and compares distance and accuracy against the pickup address on the server.
        </p>

        <label className="inline-flex items-center gap-2 px-4 h-11 rounded-full bg-eco-dark text-white text-sm font-bold cursor-pointer hover:bg-[#134232] w-fit">
          <Camera className="w-4 h-4" />
          {proofFile ? 'Retake Collection Photo' : 'Capture Collection-Proof Photo'}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            aria-label="Capture collection-proof photo"
            className="sr-only"
            onChange={handlePhotoCaptured}
          />
        </label>

        {previewUrl && (
          <img
            src={previewUrl}
            alt="Collection proof preview"
            className="w-full max-h-56 object-contain rounded-[12px] border border-eco-border bg-eco-bg"
          />
        )}

        {capturingGps && (
          <p className="text-xs font-semibold text-eco-primary flex items-center gap-1.5">
            <MapPin className="w-3.5 h-3.5 animate-pulse" />
            Capturing GPS coordinates automatically...
          </p>
        )}

        {capturedGps && (
          <div
            className={`p-3 rounded-[12px] border text-xs font-semibold ${
              withinGeofencePreview
                ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary'
                : 'bg-[#FFF7E6] border-[#F0D599] text-eco-warning'
            }`}
          >
            Auto-captured GPS: Distance {capturedGps.distanceMeters.toFixed(1)}m from pickup pin · Accuracy ±
            {capturedGps.accuracy.toFixed(0)}m{' '}
            {withinGeofencePreview
              ? '(Within 150m geofence)'
              : '(Outside 150m geofence or low accuracy — server validation will enforce limits)'}
          </div>
        )}

        {gpsError && (
          <div className="p-3 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-xs font-medium text-eco-danger" role="alert">
            {gpsError}
          </div>
        )}
      </Card>

      <Card className="space-y-4">
        <h3 className="text-base font-bold text-eco-dark flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-eco-primary" /> Step 2: Measured Weight (Optional) & Complete Collection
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
        <Button
          onClick={handleCompleteCollection}
          loading={completing}
          disabled={!proofFile || !capturedGps || capturingGps || completing}
        >
          <CheckCircle2 className="w-4 h-4" />
          Complete Collection with Photo & GPS
        </Button>
      </Card>
    </div>
  );
}
