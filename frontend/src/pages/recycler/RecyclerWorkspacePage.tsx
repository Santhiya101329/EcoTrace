import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Camera, CheckSquare, Factory, FileBadge2, QrCode, Truck } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { StatCard } from '../../components/ui/StatCard';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { DataTable } from '../../components/ui/DataTable';
import { Input } from '../../components/ui/Input';
import { apiRequest } from '../../services/api';
import { SAMPLE_RECYCLER_RECORDS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type { RecyclerRecord } from '../../types';

export function RecyclerWorkspacePage({
  section,
}: {
  section: 'dashboard' | 'incoming' | 'scan' | 'received' | 'processing' | 'certificates';
}) {
  const { isPreviewMode } = useAuth();
  const navigate = useNavigate();
  const [records, setRecords] = useState<RecyclerRecord[]>([]);
  const [qrScan, setQrScan] = useState('');
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const scannerRef = useRef<any>(null);
  const [weightInput, setWeightInput] = useState<Record<string, string>>({});
  const [notesInput, setNotesInput] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (!cameraActive || section !== 'scan') return;
    let cancelled = false;
    (async () => {
      try {
        setCameraError(null);
        const { Html5Qrcode } = await import('html5-qrcode');
        if (cancelled) return;
        const scanner = new Html5Qrcode('eco-qr-reader');
        scannerRef.current = scanner;
        await scanner.start(
          { facingMode: 'environment' },
          { fps: 10, qrbox: { width: 220, height: 220 } },
          (decodedText: string) => {
            const match = decodedText.match(/ETP-[A-Z0-9]+/i);
            const code = (match ? match[0] : decodedText).trim().toUpperCase();
            setQrScan(code);
            setCameraActive(false);
            scanner.stop().catch(() => undefined);
            navigate(`/track?qr=${encodeURIComponent(code)}`);
          },
          () => undefined
        );
      } catch (err: any) {
        setCameraError(err?.message || 'Camera unavailable or permission denied. Enter QR ID manually below.');
        setCameraActive(false);
      }
    })();
    return () => {
      cancelled = true;
      if (scannerRef.current) {
        scannerRef.current.stop().catch(() => undefined);
        scannerRef.current = null;
      }
    };
  }, [cameraActive, section, navigate]);

  const load = async () => {
    if (isPreviewMode) {
      setRecords(SAMPLE_RECYCLER_RECORDS);
      return;
    }
    try {
      const data = await apiRequest<RecyclerRecord[]>('/recycler/records');
      setRecords(data);
    } catch {
      setRecords([]);
    }
  };

  useEffect(() => {
    load();
  }, [isPreviewMode]);

  const incoming = records.filter((r) => r.status === 'collected');
  const received = records.filter((r) => r.status === 'received');
  const processed = records.filter((r) => r.status === 'processed');
  const pendingCerts = records.flatMap((r) => r.certificates).filter((c) => c.status === 'pending_verification');

  const markReceived = async (id: string, expectedQty: number) => {
    setFeedback(null);
    if (isPreviewMode) {
      setFeedback('Sample Preview: Receipt confirmation requires live recycler backend session.');
      return;
    }
    try {
      await apiRequest(`/recycler/records/${id}/receive`, {
        method: 'POST',
        body: JSON.stringify({
          received_quantity: expectedQty,
          actual_measured_weight_kg: weightInput[id] ? Number(weightInput[id]) : undefined,
        }),
      });
      setFeedback('Physical receipt confirmed.');
      await load();
    } catch (err: any) {
      setFeedback(err?.message || 'Failed to record receipt.');
    }
  };

  const markProcessed = async (id: string) => {
    setFeedback(null);
    if (isPreviewMode) {
      setFeedback('Sample Preview: Processing record requires live backend.');
      return;
    }
    try {
      await apiRequest(`/recycler/records/${id}/processing`, {
        method: 'POST',
        body: JSON.stringify({
          processing_notes: notesInput[id] || 'Processed under authorized e-waste dismantling standards.',
          actual_measured_weight_kg: weightInput[id] ? Number(weightInput[id]) : undefined,
        }),
      });
      setFeedback('Processing recorded.');
      await load();
    } catch (err: any) {
      setFeedback(err?.message || 'Failed to update processing.');
    }
  };

  const uploadCertificate = async (id: string, file: File) => {
    setFeedback(null);
    if (isPreviewMode) {
      setFeedback('Sample Preview: Certificate upload is always set to Pending Verification (only Admin can verify).');
      return;
    }
    try {
      const fd = new FormData();
      fd.append('file', file);
      await apiRequest(`/recycler/records/${id}/certificate-file`, { method: 'POST', body: fd });
      setFeedback('Certificate uploaded! Status is Pending Verification until Admin approves.');
      await load();
    } catch (err: any) {
      setFeedback(err?.message || 'Certificate upload failed.');
    }
  };

  const headingMap = {
    dashboard: 'Recycler Facility Dashboard',
    incoming: 'Incoming Collected Items',
    scan: 'Scan Item QR Passport',
    received: 'Received Items',
    processing: 'Processing Records',
    certificates: 'Certificates (Admin-Verified Only)',
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">{headingMap[section]}</h1>
        <p className="text-sm text-eco-muted">
          Authorized facilities acknowledge physical receipt and upload processing certificates. Only EcoTrace Admin can verify certificates.
        </p>
      </div>

      {feedback && (
        <div className="p-3.5 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm font-semibold text-eco-primary">
          {feedback}
        </div>
      )}

      {section === 'dashboard' && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          <StatCard title="Incoming (collected)" value={incoming.length} icon={<Truck className="w-5 h-5" />} />
          <StatCard title="Received awaiting processing" value={received.length} accent="warning" icon={<CheckSquare className="w-5 h-5" />} />
          <StatCard title="Processed items" value={processed.length} accent="green" icon={<Factory className="w-5 h-5" />} />
          <StatCard title="Pending cert verification" value={pendingCerts.length} icon={<FileBadge2 className="w-5 h-5" />} />
        </div>
      )}

      {section === 'scan' && (
        <Card className="space-y-4 max-w-xl">
          <p className="text-sm text-eco-muted">
            Scanning identifies the passport only—it never grants write permission by itself.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button type="button" variant="outline" onClick={() => setCameraActive((v) => !v)}>
              <Camera className="w-4 h-4" />
              {cameraActive ? 'Stop Camera Scanner' : 'Use Camera QR Scanner'}
            </Button>
          </div>
          {cameraError && (
            <p className="text-xs font-medium text-eco-warning bg-[#FFF7E6] border border-[#F0D599] rounded-[10px] p-2.5">
              {cameraError}
            </p>
          )}
          {cameraActive && (
            <div id="eco-qr-reader" className="w-full max-w-sm rounded-[12px] overflow-hidden border border-eco-border" />
          )}
          <Input
            label="Passport QR ID"
            value={qrScan}
            onChange={(e) => setQrScan(e.target.value)}
            placeholder="ETP-..."
          />
          <Link to={`/track?qr=${encodeURIComponent(qrScan.trim().toUpperCase())}`}>
            <Button disabled={!qrScan.trim()}>
              <QrCode className="w-4 h-4" />
              Inspect Passport
            </Button>
          </Link>
        </Card>
      )}

      {section !== 'scan' && (
        <Card className="space-y-4">
          <DataTable
            data={
              section === 'incoming'
                ? incoming
                : section === 'received'
                ? received
                : section === 'processing'
                ? processed
                : records
            }
            rowKey={(r) => r.id}
            emptyMessage="No facility records in this queue."
            columns={[
              {
                key: 'item',
                header: 'Item / QR',
                render: (r) => (
                  <div>
                    <p className="font-bold text-eco-dark">{r.item_name}</p>
                    <p className="text-xs text-eco-muted">{r.request_code} · {r.qr_id}</p>
                  </div>
                ),
              },
              { key: 'qty', header: 'Qty', render: (r) => `${r.received_quantity ?? '—'} / ${r.expected_quantity}` },
              {
                key: 'weight',
                header: 'Actual Weight',
                render: (r) => (
                  <div className="space-y-1">
                    {r.actual_weight_kg ? (
                      <span className="text-xs font-semibold">
                        {r.actual_weight_kg} kg ({r.weight_verified ? 'Verified' : 'Unverified'})
                      </span>
                    ) : (
                      <input
                        type="number"
                        step="0.1"
                        placeholder="kg"
                        value={weightInput[r.id] || ''}
                        onChange={(e) => setWeightInput((p) => ({ ...p, [r.id]: e.target.value }))}
                        className="w-20 h-8 px-2 rounded-lg border border-eco-border text-xs"
                      />
                    )}
                  </div>
                ),
              },
              { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
              {
                key: 'actions',
                header: 'Action',
                render: (r) => (
                  <div className="flex flex-wrap gap-2">
                    {r.status === 'collected' && (
                      <Button size="sm" onClick={() => markReceived(r.id, r.expected_quantity)}>
                        Confirm receipt
                      </Button>
                    )}
                    {r.status === 'received' && (
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          placeholder="Processing notes"
                          value={notesInput[r.id] || ''}
                          onChange={(e) => setNotesInput((p) => ({ ...p, [r.id]: e.target.value }))}
                          className="h-8 px-2 rounded-lg border border-eco-border text-xs w-36"
                        />
                        <Button size="sm" onClick={() => markProcessed(r.id)}>Mark processed</Button>
                      </div>
                    )}
                    {r.status === 'processed' && (
                      <label className="inline-flex items-center px-3 h-8 rounded-full border border-eco-primary text-xs font-semibold text-eco-primary cursor-pointer hover:bg-eco-bg">
                        Upload cert
                        <input
                          type="file"
                          accept="application/pdf,image/png,image/jpeg"
                          className="sr-only"
                          onChange={(e) => e.target.files?.[0] && uploadCertificate(r.id, e.target.files[0])}
                        />
                      </label>
                    )}
                  </div>
                ),
              },
            ]}
          />
        </Card>
      )}
    </div>
  );
}
