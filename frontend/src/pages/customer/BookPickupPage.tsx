import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { AlertTriangle, CheckCircle2, LocateFixed, Upload } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { LocationPickerMap } from '../../components/maps/LocationPickerMap';
import { apiRequest } from '../../services/api';
import { useAuth } from '../../hooks/useAuth';
import { useGeolocation } from '../../hooks/useGeolocation';
import { EWASTE_CATEGORIES, TIME_SLOTS } from '../../utils/constants';

// IMPORTANT: Intentionally NO estimated_weight field anywhere in this schema or form.
const bookingSchema = z.object({
  category: z.string().min(2, 'Select an e-waste category'),
  item_name: z.string().min(2, 'Enter the item name'),
  quantity: z.coerce.number().int().min(1, 'Minimum quantity is 1').max(500, 'Max 500 items per booking'),
  description: z.string().max(1000).optional(),
  address_line: z.string().min(6, 'Provide a complete pickup address'),
  city: z.string().trim().min(2, 'Enter your city (at least 2 characters)').max(100),
  postal_code: z.string().max(20).optional(),
  preferred_date: z.string().min(8, 'Select a preferred pickup date'),
  preferred_time_slot: z.string().min(3, 'Select a preferred time slot'),
});

type BookingFormValues = z.infer<typeof bookingSchema>;

interface ImageValidationInfo {
  photo_url: string;
  signed_preview_url?: string | null;
  photo_hash: string;
  predicted_label?: string | null;
  confidence?: number | null;
  match_status: string;
  duplicate_image_detected: boolean;
  outcome: string;
  notes: string;
}

export function BookPickupPage() {
  const { user, isPreviewMode } = useAuth();
  const navigate = useNavigate();
  const geo = useGeolocation();

  const [lat, setLat] = useState(13.0604);
  const [lng, setLng] = useState(80.2496);
  const [photoInfo, setPhotoInfo] = useState<ImageValidationInfo | null>(null);
  const [photoFileName, setPhotoFileName] = useState<string>('');
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const tomorrow = new Date(Date.now() + 86400000).toISOString().split('T')[0];

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<BookingFormValues>({
    resolver: zodResolver(bookingSchema),
    defaultValues: {
      category: 'Laptop',
      quantity: 1,
      city: user?.city || '',
      preferred_date: tomorrow,
      preferred_time_slot: TIME_SLOTS[0],
    },
  });

  const selectedCategory = watch('category');
  const itemName = watch('item_name') || selectedCategory;

  const handleUseGps = async () => {
    try {
      const c = await geo.requestLocation();
      setLat(Number(c.latitude.toFixed(6)));
      setLng(Number(c.longitude.toFixed(6)));
    } catch {
      // geo.error displays message
    }
  };

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setPhotoFileName(file.name);

    if (isPreviewMode) {
      const isMismatch =
        file.name.toLowerCase().includes('tv') && selectedCategory.toLowerCase() === 'laptop';
      setPhotoInfo({
        photo_url: '',
        photo_hash: 'preview-hash',
        predicted_label: isMismatch ? 'Television' : selectedCategory,
        confidence: isMismatch ? 0.78 : 0.84,
        match_status: isMismatch ? 'mismatch' : 'match',
        duplicate_image_detected: false,
        outcome: isMismatch ? 'needs_review' : 'valid',
        notes: isMismatch
          ? 'Sample preview mismatch check: photo looks like Television while Laptop was selected. Will be flagged for review (not auto-rejected).'
          : 'Sample preview image check passed.',
      });
      return;
    }

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append('category', selectedCategory);
      formData.append('item_name', itemName);
      formData.append('file', file);
      const res = await apiRequest<ImageValidationInfo>('/validation/image', {
        method: 'POST',
        body: formData,
      });
      setPhotoInfo(res);
    } catch (err: any) {
      setError(err?.message || 'Image validation failed.');
      setPhotoInfo(null);
    } finally {
      setUploading(false);
    }
  };

  const onSubmit = async (values: BookingFormValues) => {
    setError(null);
    setSuccessMsg(null);
    if (isPreviewMode) {
      setSuccessMsg(
        'Sample Preview Mode: Booking form validated locally. Connect the live FastAPI backend to save to PostgreSQL/SQLite.'
      );
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiRequest<{ request_code: string; status: string; validation_notes?: string }>(
        '/pickups',
        {
          method: 'POST',
          body: JSON.stringify({
            ...values,
            latitude: lat,
            longitude: lng,
            photo_url: photoInfo?.photo_url || undefined,
            photo_hash: photoInfo?.photo_hash || undefined,
            image_predicted_label: photoInfo?.predicted_label || undefined,
            image_confidence: photoInfo?.confidence ?? undefined,
          }),
        }
      );
      setSuccessMsg(
        `Pickup ${created.request_code} created! Status: ${created.status}. ${created.validation_notes || ''}`
      );
      setTimeout(() => navigate('/customer/dashboard'), 1600);
    } catch (err: any) {
      setError(err?.message || 'Failed to submit pickup request.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Book an e-waste pickup</h1>
        <p className="text-sm text-eco-muted mt-1">
          Tell us what you are recycling and pin your location. Actual weight is measured by the collector or recycler—you never need to guess weight.
        </p>
      </div>

      {error && (
        <div className="p-4 rounded-[12px] bg-[#FDECEC] border border-[#F2B8B5] text-sm text-eco-danger font-medium" role="alert">
          {error}
        </div>
      )}

      {successMsg && (
        <div className="p-4 rounded-[12px] bg-[#E5F7ED] border border-[#B7E4CC] text-sm text-eco-primary font-semibold flex items-start gap-2.5" role="status">
          <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
          <span>{successMsg}</span>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <Card className="space-y-5">
          <h2 className="text-lg font-bold text-eco-dark">1. Item details</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="E-waste category"
              required
              options={EWASTE_CATEGORIES}
              error={errors.category?.message}
              {...register('category')}
            />
            <Input
              label="Quantity"
              type="number"
              min={1}
              max={500}
              required
              error={errors.quantity?.message}
              {...register('quantity')}
            />
          </div>
          <Input
            label="Item name"
            required
            placeholder="e.g. Dell Inspiron 15 Laptop (old)"
            error={errors.item_name?.message}
            {...register('item_name')}
          />
          <div className="space-y-1.5">
            <label htmlFor="item-desc" className="block text-sm font-semibold text-eco-dark">
              Condition notes (optional)
            </label>
            <textarea
              id="item-desc"
              rows={2}
              className="w-full p-3 rounded-[12px] border border-eco-border text-sm text-eco-dark focus:border-eco-primary focus:outline-none"
              placeholder="Any accessories included, battery swelling, or pickup instructions..."
              {...register('description')}
            />
          </div>

          {/* Photo verification upload */}
          <div className="space-y-2">
            <label htmlFor="item-photo" className="block text-sm font-semibold text-eco-dark">
              Item photo (for AI-assisted verification & duplicate check)
            </label>
            <div className="flex flex-wrap items-center gap-3">
              <label
                htmlFor="item-photo"
                className="inline-flex items-center gap-2 px-4 h-11 rounded-[12px] border border-dashed border-eco-primary bg-eco-bg/70 text-sm font-semibold text-eco-primary cursor-pointer hover:bg-eco-bg"
              >
                <Upload className="w-4 h-4" />
                {uploading ? 'Checking image...' : photoFileName || 'Upload JPG / PNG / WebP'}
              </label>
              <input
                id="item-photo"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handlePhotoUpload}
                className="sr-only"
              />
              <span className="text-xs text-eco-muted">Max 8 MB. Uncertain results go to review, never auto-rejected.</span>
            </div>

            {photoInfo && (
              <div
                className={`p-3.5 rounded-[12px] border text-xs flex items-start gap-2.5 ${
                  photoInfo.outcome === 'needs_review'
                    ? 'bg-[#FFF7E6] border-[#F0D599] text-eco-warning'
                    : 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary'
                }`}
              >
                {photoInfo.outcome === 'needs_review' ? (
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                ) : (
                  <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                )}
                <div className="space-y-0.5 flex-1">
                  <p className="font-bold">
                    Image check: {photoInfo.match_status.toUpperCase()} · Prediction:{' '}
                    {photoInfo.predicted_label || 'Uncertain'}
                  </p>
                  <p>{photoInfo.notes}</p>
                </div>
                {(photoInfo.signed_preview_url || photoInfo.photo_url.startsWith('/uploads/')) && (
                  <img
                    src={photoInfo.signed_preview_url || photoInfo.photo_url}
                    alt="Uploaded item preview"
                    className="w-14 h-14 rounded-[10px] object-cover border border-eco-border shrink-0"
                  />
                )}
              </div>
            )}
          </div>
        </Card>

        <Card className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-bold text-eco-dark">2. Pickup location & schedule</h2>
            <Button type="button" variant="outline" size="sm" onClick={handleUseGps} loading={geo.loading}>
              <LocateFixed className="w-4 h-4" />
              Use current GPS
            </Button>
          </div>
          {geo.error && <p className="text-xs font-medium text-eco-danger">{geo.error}</p>}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="sm:col-span-2">
              <Input
                label="Pickup address"
                required
                placeholder="Street, apartment/building, landmark"
                error={errors.address_line?.message}
                {...register('address_line')}
              />
            </div>
            <Input
              label="City"
              required
              placeholder="Enter your city"
              error={errors.city?.message}
              {...register('city')}
            />
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-eco-muted">
              <span className="font-semibold text-eco-dark">Pin exact location on OpenStreetMap</span>
              <span>
                Coordinates: {lat.toFixed(5)}, {lng.toFixed(5)}
              </span>
            </div>
            <LocationPickerMap
              latitude={lat}
              longitude={lng}
              onChange={(nextLat, nextLng) => {
                setLat(nextLat);
                setLng(nextLng);
              }}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Preferred pickup date"
              type="date"
              min={tomorrow}
              required
              error={errors.preferred_date?.message}
              {...register('preferred_date')}
            />
            <Select
              label="Preferred time slot"
              required
              options={TIME_SLOTS}
              error={errors.preferred_time_slot?.message}
              {...register('preferred_time_slot')}
            />
          </div>
        </Card>

        <div className="flex justify-end gap-3">
          <Button type="button" variant="outline" onClick={() => navigate('/customer/dashboard')}>
            Cancel
          </Button>
          <Button type="submit" loading={submitting}>
            Submit pickup request
          </Button>
        </div>
      </form>
    </div>
  );
}
