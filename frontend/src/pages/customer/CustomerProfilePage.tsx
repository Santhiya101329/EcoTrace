import React, { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Button } from '../../components/ui/Button';
import { useAuth } from '../../hooks/useAuth';
import { apiRequest } from '../../services/api';

export function ProfilePage() {
  const { user, isPreviewMode, refreshProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [lang, setLang] = useState<'en' | 'ta'>(user?.preferred_language || 'en');
  const [msg, setMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const onSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    if (isPreviewMode) {
      setMsg('Sample Preview Mode: Profile updates require a live backend session.');
      return;
    }
    setSaving(true);
    try {
      await apiRequest('/profiles/me', {
        method: 'PATCH',
        body: JSON.stringify({ full_name: fullName, phone, preferred_language: lang }),
      });
      await refreshProfile();
      setMsg('Profile updated.');
    } catch (err: any) {
      setMsg(err?.message || 'Update failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Profile Settings</h1>
      <Card>
        <form onSubmit={onSave} className="space-y-4">
          <Input label="Email" value={user?.email || ''} disabled />
          <Input label="Role (server-enforced)" value={user?.role?.toUpperCase() || ''} disabled />
          <Input label="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          <Input label="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
          <Select
            label="Preferred Assistant Language"
            value={lang}
            onChange={(e) => setLang(e.target.value as 'en' | 'ta')}
            options={[
              { value: 'en', label: 'English' },
              { value: 'ta', label: 'தமிழ் (Tamil)' },
            ]}
          />
          {msg && <p className="text-sm font-semibold text-eco-primary">{msg}</p>}
          <Button type="submit" loading={saving}>Save changes</Button>
        </form>
      </Card>
    </div>
  );
}
