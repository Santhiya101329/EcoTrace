import React, { useEffect, useState } from 'react';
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
  const [city, setCity] = useState(user?.city || '');
  const [lang, setLang] = useState<'en' | 'ta'>(user?.preferred_language || 'en');
  const [msg, setMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
      setPhone(user.phone || '');
      setCity(user.city || '');
      setLang(user.preferred_language || 'en');
    }
  }, [user]);

  const onSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErrMsg(null);

    const trimmedName = fullName.trim();
    const trimmedCity = city.trim();
    if (trimmedName.length < 2) {
      setErrMsg('Full name must be at least 2 characters.');
      return;
    }
    if (trimmedCity.length < 2) {
      setErrMsg('Please enter your city (at least 2 characters).');
      return;
    }
    if (isPreviewMode) {
      setMsg('Sample Preview Mode: Profile updates require a live backend session.');
      return;
    }
    setSaving(true);
    try {
      await apiRequest('/profiles/me', {
        method: 'PATCH',
        body: JSON.stringify({
          full_name: trimmedName,
          phone: phone.trim(),
          city: trimmedCity,
          preferred_language: lang,
        }),
      });
      await refreshProfile();
      setMsg('Profile updated.');
    } catch (err: any) {
      setErrMsg(err?.message || 'Update failed.');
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
          <Input label="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 98XXXXXXXX" />
          <Input
            label="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder="Enter your city"
            required
          />
          <Select
            label="Preferred Assistant Language"
            value={lang}
            onChange={(e) => setLang(e.target.value as 'en' | 'ta')}
            options={[
              { value: 'en', label: 'English' },
              { value: 'ta', label: 'தமிழ் (Tamil)' },
            ]}
          />
          {errMsg && <p className="text-sm font-semibold text-eco-danger" role="alert">{errMsg}</p>}
          {msg && <p className="text-sm font-semibold text-eco-primary" role="status">{msg}</p>}
          <Button type="submit" loading={saving}>Save changes</Button>
        </form>
      </Card>
    </div>
  );
}
