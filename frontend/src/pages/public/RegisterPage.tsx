import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { useAuth } from '../../hooks/useAuth';
import { SUPPORTED_CITIES } from '../../utils/constants';

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<'customer' | 'collector'>('customer');
  const [city, setCity] = useState<string>(SUPPORTED_CITIES[0]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user = await register({
        full_name: fullName,
        email,
        phone: phone || undefined,
        password,
        requested_role: role,
        service_city: city,
      });
      navigate(`/${user.role}/dashboard`);
    } catch (err: any) {
      setError(err?.message || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-xl mx-auto px-4 sm:px-6 py-12">
      <Card className="space-y-6">
        <div className="space-y-1.5">
          <h1 className="text-2xl font-extrabold text-eco-dark">Create your EcoTrace account</h1>
          <p className="text-sm text-eco-muted">
            Public sign-up is for Customers (or Collector applications pending Admin approval).
            Admin and Authorized Recycler accounts are provisioned exclusively by EcoTrace Admin.
          </p>
        </div>

        {error && (
          <div className="flex items-start gap-2.5 p-3.5 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-eco-danger text-sm" role="alert">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <Input label="Full name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
          <Input label="Email address" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <Input label="Phone number (optional)" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 98XXXXXXXX" />
          <Input
            label="Password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            helperText="Minimum 8 characters"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="Account type"
              value={role}
              onChange={(e) => setRole(e.target.value as 'customer' | 'collector')}
              options={[
                { value: 'customer', label: 'Customer' },
                { value: 'collector', label: 'Collector (Requires Admin Approval)' },
              ]}
            />
            <Select
              label="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              options={SUPPORTED_CITIES}
            />
          </div>

          {role === 'collector' && (
            <div className="p-3.5 rounded-[12px] bg-[#FFF7E6] border border-[#F0D599] text-xs font-medium text-eco-warning">
              Collector accounts start in pending approval status until an Admin authorizes your profile.
            </div>
          )}

          <Button type="submit" fullWidth loading={loading}>
            Register account
          </Button>
        </form>

        <p className="text-sm text-center text-eco-muted">
          Already registered?{' '}
          <Link to="/login" className="font-bold text-eco-primary hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
