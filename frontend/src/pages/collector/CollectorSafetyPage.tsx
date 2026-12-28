import React, { useEffect, useState } from 'react';
import { PhoneCall, ShieldAlert, CheckCircle2, UserPlus } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { ConfirmationDialog } from '../../components/ui/ConfirmationDialog';
import { apiRequest } from '../../services/api';
import { useAuth } from '../../hooks/useAuth';
import { useGeolocation } from '../../hooks/useGeolocation';

interface Contact {
  id: string;
  name: string;
  relationship?: string;
  phone: string;
  is_primary: boolean;
}

export function CollectorSafetyPage() {
  const { isPreviewMode } = useAuth();
  const geo = useGeolocation();
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [rel, setRel] = useState('');
  const [confirmSos, setConfirmSos] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadContacts = async () => {
    if (isPreviewMode) return;
    apiRequest<Contact[]>('/safety/trusted-contacts').then(setContacts).catch(() => undefined);
  };

  useEffect(() => {
    loadContacts();
  }, [isPreviewMode]);

  const handleCheckIn = async () => {
    setFeedback(null);
    if (isPreviewMode) {
      setFeedback('Sample Preview: Routine safety check-in recorded locally.');
      return;
    }
    try {
      let lat: number | undefined;
      let lng: number | undefined;
      try {
        const c = await geo.requestLocation();
        lat = c.latitude;
        lng = c.longitude;
      } catch {
        // Check-in still allowed without GPS
      }
      await apiRequest('/safety/check-in', {
        method: 'POST',
        body: JSON.stringify({ note: 'Routine safety check-in OK', latitude: lat, longitude: lng }),
      });
      setFeedback('Safety check-in recorded.');
    } catch (err: any) {
      setFeedback(err?.message || 'Check-in failed.');
    }
  };

  const handleSos = async () => {
    setConfirmSos(false);
    if (isPreviewMode) {
      setFeedback(
        'Sample Preview: SOS alert simulated. Remember: an in-app SOS alert does NOT guarantee emergency service response. Call 112 in India if in danger.'
      );
      return;
    }
    try {
      let lat: number | undefined;
      let lng: number | undefined;
      try {
        const c = await geo.requestLocation();
        lat = c.latitude;
        lng = c.longitude;
      } catch {
        // Send SOS even if GPS is unavailable
      }
      const res = await apiRequest<{ disclaimer: string }>('/safety/sos', {
        method: 'POST',
        body: JSON.stringify({
          message: 'Collector triggered SOS emergency alert',
          latitude: lat,
          longitude: lng,
        }),
      });
      setFeedback(res.disclaimer);
    } catch (err: any) {
      setFeedback(err?.message || 'Could not send SOS alert. Dial 112 directly.');
    }
  };

  const addContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isPreviewMode) {
      setContacts((prev) => [...prev, { id: String(Date.now()), name, phone, relationship: rel, is_primary: prev.length === 0 }]);
      setName('');
      setPhone('');
      setRel('');
      return;
    }
    try {
      await apiRequest('/safety/trusted-contacts', {
        method: 'POST',
        body: JSON.stringify({ name, phone, relationship: rel, is_primary: contacts.length === 0 }),
      });
      setName('');
      setPhone('');
      setRel('');
      await loadContacts();
    } catch (err: any) {
      setFeedback(err?.message || 'Failed to add contact.');
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Collector Safety Center</h1>
        <p className="text-sm text-eco-muted mt-1">
          Important: In-app SOS alerts notify the EcoTrace admin dashboard only and do NOT guarantee emergency service response.
        </p>
      </div>

      {feedback && (
        <div className="p-4 rounded-[12px] bg-[#FFF7E6] border border-[#F0D599] text-sm font-semibold text-eco-dark">
          {feedback}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="bg-[#FDECEC] border-[#F2B8B5] space-y-4">
          <div className="flex items-center gap-2 text-eco-danger font-extrabold text-lg">
            <ShieldAlert className="w-6 h-6" />
            Emergency SOS
          </div>
          <p className="text-sm text-eco-dark">
            Use if you feel unsafe during a pickup. Sends an alert with your latest coordinates (if permitted) to the admin safety dashboard.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button variant="danger" onClick={() => setConfirmSos(true)}>
              Trigger SOS Alert
            </Button>
            <a
              href="tel:112"
              className="inline-flex items-center gap-2 px-5 h-12 rounded-full bg-eco-dark text-white text-sm font-bold hover:bg-[#134232]"
            >
              <PhoneCall className="w-4 h-4" />
              Dial 112 (India)
            </a>
          </div>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center gap-2 text-eco-primary font-extrabold text-lg">
            <CheckCircle2 className="w-6 h-6" />
            Scheduled Check-In
          </div>
          <p className="text-sm text-eco-muted">
            Log a quick confirmation during active shifts so admins know you are safe.
          </p>
          <Button onClick={handleCheckIn}>Check in safely now</Button>
        </Card>
      </div>

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark flex items-center gap-2">
          <UserPlus className="w-5 h-5 text-eco-primary" />
          Trusted Emergency Contacts
        </h2>
        <form onSubmit={addContact} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <Input label="Name" required value={name} onChange={(e) => setName(e.target.value)} />
          <Input label="Relationship" value={rel} onChange={(e) => setRel(e.target.value)} placeholder="Sister / Friend" />
          <Input label="Phone" required value={phone} onChange={(e) => setPhone(e.target.value)} />
          <Button type="submit">Add contact</Button>
        </form>
        <div className="divide-y divide-eco-border/70">
          {contacts.length === 0 ? (
            <p className="text-sm text-eco-muted pt-2">No trusted contacts configured yet.</p>
          ) : (
            contacts.map((c) => (
              <div key={c.id} className="py-2.5 flex items-center justify-between text-sm">
                <span className="font-semibold text-eco-dark">
                  {c.name} {c.relationship ? `(${c.relationship})` : ''}
                </span>
                <span className="text-eco-muted">{c.phone}</span>
              </div>
            ))
          )}
        </div>
      </Card>

      <ConfirmationDialog
        open={confirmSos}
        title="Trigger Emergency SOS Alert?"
        description="This creates a critical SOS alert on the EcoTrace admin dashboard. It does NOT directly dispatch police or ambulance services—dial 112 in India if you are in immediate danger."
        confirmLabel="Yes, send SOS alert"
        danger
        onConfirm={handleSos}
        onCancel={() => setConfirmSos(false)}
      />
    </div>
  );
}
