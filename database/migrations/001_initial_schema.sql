-- =============================================================================
-- EcoTrace - Initial PostgreSQL / Supabase Database Schema (Migration 001)
-- =============================================================================
-- Contains all 20 required tables with UUID primary keys, foreign keys,
-- constraints, indexes, and updated_at triggers.
-- NOTE: No mandatory customer estimated-weight field is included on pickup_requests.
-- Actual measured weight is recorded by collector/recycler with verification status.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Helper trigger for updated_at timestamps
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. organizations
CREATE TABLE IF NOT EXISTS organizations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(160) NOT NULL,
  org_type VARCHAR(40) NOT NULL CHECK (org_type IN ('platform', 'recycler', 'business', 'collector_partner')),
  registration_number VARCHAR(100),
  city VARCHAR(100),
  address TEXT,
  is_verified BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. users
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  auth_user_id UUID UNIQUE, -- Links to Supabase auth.users.id when using Supabase Auth
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255), -- Used only for local standalone auth mode
  full_name VARCHAR(160) NOT NULL,
  phone VARCHAR(30),
  role VARCHAR(30) NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'collector', 'recycler', 'admin')),
  organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  is_approved BOOLEAN NOT NULL DEFAULT TRUE, -- Admin/Recycler require controlled approval
  preferred_language VARCHAR(16) NOT NULL DEFAULT 'en',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- 3. collector_profiles
CREATE TABLE IF NOT EXISTS collector_profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  vehicle_type VARCHAR(60) NOT NULL DEFAULT 'ev_van',
  vehicle_number VARCHAR(40),
  service_city VARCHAR(100) NOT NULL,
  service_area_radius_km NUMERIC(6,2) NOT NULL DEFAULT 15.0,
  is_available BOOLEAN NOT NULL DEFAULT TRUE,
  active_workload INTEGER NOT NULL DEFAULT 0 CHECK (active_workload >= 0),
  max_capacity INTEGER NOT NULL DEFAULT 8 CHECK (max_capacity > 0),
  current_latitude DOUBLE PRECISION,
  current_longitude DOUBLE PRECISION,
  last_location_at TIMESTAMPTZ,
  last_check_in_at TIMESTAMPTZ,
  check_in_interval_minutes INTEGER NOT NULL DEFAULT 60,
  rating NUMERIC(3,2) NOT NULL DEFAULT 5.00,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_collector_availability ON collector_profiles(service_city, is_available);

-- 4. recycler_profiles
CREATE TABLE IF NOT EXISTS recycler_profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
  facility_name VARCHAR(180) NOT NULL,
  authorization_license_no VARCHAR(120) NOT NULL UNIQUE,
  service_city VARCHAR(100) NOT NULL,
  address TEXT NOT NULL,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  accepted_categories JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_authorized BOOLEAN NOT NULL DEFAULT FALSE, -- Verified by Admin
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_recycler_city ON recycler_profiles(service_city, is_authorized);

-- 5. pickup_requests (NO mandatory customer estimated_weight column)
CREATE TABLE IF NOT EXISTS pickup_requests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  request_code VARCHAR(32) NOT NULL UNIQUE,
  customer_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  category VARCHAR(80) NOT NULL,
  item_name VARCHAR(180) NOT NULL,
  quantity INTEGER NOT NULL CHECK (quantity > 0 AND quantity <= 500),
  description TEXT,
  photo_url TEXT,
  photo_hash VARCHAR(128), -- Perceptual hash for duplicate detection
  address_line TEXT NOT NULL,
  city VARCHAR(100) NOT NULL,
  postal_code VARCHAR(20),
  latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
  preferred_date DATE NOT NULL,
  preferred_time_slot VARCHAR(40) NOT NULL,
  priority VARCHAR(20) NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high', 'bulk')),
  status VARCHAR(40) NOT NULL DEFAULT 'pending' CHECK (
    status IN (
      'pending', 'needs_review', 'approved', 'assigned', 'assignment_failed',
      'on_the_way', 'collected', 'received', 'processed', 'rejected', 'cancelled'
    )
  ),
  validation_status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (
    validation_status IN ('pending', 'valid', 'needs_review', 'rejected')
  ),
  validation_notes TEXT,
  assigned_recycler_id UUID REFERENCES recycler_profiles(id) ON DELETE SET NULL,
  actual_measured_weight_kg NUMERIC(10,3) CHECK (actual_measured_weight_kg IS NULL OR actual_measured_weight_kg > 0),
  weight_verification_status VARCHAR(20) NOT NULL DEFAULT 'not_recorded' CHECK (
    weight_verification_status IN ('not_recorded', 'unverified', 'verified')
  ),
  cancellation_reason TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_pickups_customer ON pickup_requests(customer_id);
CREATE INDEX IF NOT EXISTS idx_pickups_status ON pickup_requests(status);
CREATE INDEX IF NOT EXISTS idx_pickups_city_date ON pickup_requests(city, preferred_date);
CREATE INDEX IF NOT EXISTS idx_pickups_photo_hash ON pickup_requests(photo_hash);

-- 6. items (E-Waste Digital Passports)
CREATE TABLE IF NOT EXISTS items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pickup_request_id UUID NOT NULL REFERENCES pickup_requests(id) ON DELETE CASCADE,
  qr_id VARCHAR(64) NOT NULL UNIQUE,
  category VARCHAR(80) NOT NULL,
  item_name VARCHAR(180) NOT NULL,
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  condition_notes TEXT,
  passport_status VARCHAR(40) NOT NULL DEFAULT 'pending' CHECK (
    passport_status IN (
      'pending', 'needs_review', 'approved', 'assigned', 'assignment_failed',
      'on_the_way', 'collected', 'received', 'processed', 'rejected', 'cancelled'
    )
  ),
  actual_weight_kg NUMERIC(10,3),
  weight_verified BOOLEAN NOT NULL DEFAULT FALSE,
  received_quantity INTEGER,
  processing_notes TEXT,
  received_at TIMESTAMPTZ,
  processed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_items_qr_id ON items(qr_id);
CREATE INDEX IF NOT EXISTS idx_items_pickup ON items(pickup_request_id);

-- 7. assignments
CREATE TABLE IF NOT EXISTS assignments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pickup_request_id UUID NOT NULL REFERENCES pickup_requests(id) ON DELETE CASCADE,
  collector_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  status VARCHAR(30) NOT NULL DEFAULT 'offered' CHECK (
    status IN ('offered', 'accepted', 'rejected', 'timed_out', 'on_the_way', 'arrived', 'completed', 'cancelled')
  ),
  distance_km NUMERIC(8,3),
  assignment_score NUMERIC(8,3),
  assignment_reason TEXT,
  attempt_number INTEGER NOT NULL DEFAULT 1,
  rejection_reason TEXT,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  offered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  responded_at TIMESTAMPTZ,
  started_trip_at TIMESTAMPTZ,
  arrived_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_assignments_pickup ON assignments(pickup_request_id);
CREATE INDEX IF NOT EXISTS idx_assignments_collector ON assignments(collector_id, status);
-- Prevent multiple active assignments for the same pickup request simultaneously
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_assignment_per_pickup
  ON assignments(pickup_request_id) WHERE is_active = TRUE;

-- 8. trip_locations (active trip GPS tracking only)
CREATE TABLE IF NOT EXISTS trip_locations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  assignment_id UUID NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  collector_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
  accuracy_meters DOUBLE PRECISION,
  distance_to_pickup_meters DOUBLE PRECISION,
  within_geofence BOOLEAN NOT NULL DEFAULT FALSE,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_trip_locations_assignment ON trip_locations(assignment_id, recorded_at DESC);

-- 9. handovers (GPS + Hashed OTP + Dual Confirmation)
CREATE TABLE IF NOT EXISTS handovers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pickup_request_id UUID NOT NULL UNIQUE REFERENCES pickup_requests(id) ON DELETE CASCADE,
  assignment_id UUID NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  otp_hash VARCHAR(128) NOT NULL,
  otp_expires_at TIMESTAMPTZ NOT NULL,
  otp_attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 5,
  otp_verified BOOLEAN NOT NULL DEFAULT FALSE,
  otp_verified_at TIMESTAMPTZ,
  gps_verified BOOLEAN NOT NULL DEFAULT FALSE,
  verified_distance_meters DOUBLE PRECISION,
  verified_accuracy_meters DOUBLE PRECISION,
  customer_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  collector_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  actual_measured_weight_kg NUMERIC(10,3),
  weight_status VARCHAR(20) NOT NULL DEFAULT 'not_recorded' CHECK (
    weight_status IN ('not_recorded', 'unverified', 'verified')
  ),
  evidence_photo_url TEXT,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. certificates (Recycler uploaded, Admin verified only)
CREATE TABLE IF NOT EXISTS certificates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  item_id UUID NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  recycler_id UUID NOT NULL REFERENCES recycler_profiles(id) ON DELETE RESTRICT,
  certificate_number VARCHAR(80) NOT NULL UNIQUE,
  file_url TEXT NOT NULL,
  file_name VARCHAR(255) NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'pending_verification' CHECK (
    status IN ('uploaded', 'pending_verification', 'verified', 'rejected')
  ),
  processing_method VARCHAR(120),
  verified_by UUID REFERENCES users(id) ON DELETE SET NULL,
  verification_notes TEXT,
  verified_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_certificates_status ON certificates(status);
CREATE INDEX IF NOT EXISTS idx_certificates_recycler ON certificates(recycler_id);

-- 11. complaints (Two-way: customer and collector)
CREATE TABLE IF NOT EXISTS complaints (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pickup_request_id UUID REFERENCES pickup_requests(id) ON DELETE SET NULL,
  reporter_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  reporter_role VARCHAR(30) NOT NULL CHECK (reporter_role IN ('customer', 'collector', 'recycler')),
  category VARCHAR(80) NOT NULL,
  subject VARCHAR(180) NOT NULL,
  description TEXT NOT NULL,
  evidence_url TEXT,
  status VARCHAR(30) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'under_review', 'resolved', 'rejected')),
  assigned_admin_id UUID REFERENCES users(id) ON DELETE SET NULL,
  resolution_notes TEXT,
  resolved_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
CREATE INDEX IF NOT EXISTS idx_complaints_reporter ON complaints(reporter_id);

-- 12. alerts (SOS, missed check-ins, safety & anomaly alerts)
CREATE TABLE IF NOT EXISTS alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  assignment_id UUID REFERENCES assignments(id) ON DELETE SET NULL,
  alert_type VARCHAR(40) NOT NULL CHECK (alert_type IN ('sos', 'missed_check_in', 'unsafe_situation', 'fraud_flag')),
  severity VARCHAR(20) NOT NULL DEFAULT 'high' CHECK (severity IN ('low', 'medium', 'high', 'critical')),
  message TEXT NOT NULL,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  status VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
  resolved_by UUID REFERENCES users(id) ON DELETE SET NULL,
  resolution_notes TEXT,
  resolved_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status, severity);

-- 13. notifications
CREATE TABLE IF NOT EXISTS notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title VARCHAR(180) NOT NULL,
  body TEXT NOT NULL,
  notification_type VARCHAR(40) NOT NULL DEFAULT 'info',
  related_entity_type VARCHAR(40),
  related_entity_id UUID,
  channel VARCHAR(20) NOT NULL DEFAULT 'in_app' CHECK (channel IN ('in_app', 'browser')),
  delivery_status VARCHAR(20) NOT NULL DEFAULT 'stored' CHECK (delivery_status IN ('stored', 'delivered', 'failed')),
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);

-- 14. bulk_pickup_groups
CREATE TABLE IF NOT EXISTS bulk_pickup_groups (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  group_code VARCHAR(32) NOT NULL UNIQUE,
  city VARCHAR(100) NOT NULL,
  category_group VARCHAR(80) NOT NULL,
  preferred_date DATE NOT NULL,
  preferred_time_slot VARCHAR(40) NOT NULL,
  distance_threshold_km NUMERIC(6,2) NOT NULL DEFAULT 2.0,
  estimated_route_distance_km NUMERIC(8,3) NOT NULL DEFAULT 0.0,
  total_quantity INTEGER NOT NULL DEFAULT 0,
  status VARCHAR(30) NOT NULL DEFAULT 'suggested' CHECK (status IN ('suggested', 'approved', 'assigned', 'completed', 'cancelled')),
  assigned_collector_id UUID REFERENCES users(id) ON DELETE SET NULL,
  approved_by UUID REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 15. bulk_pickup_group_members
CREATE TABLE IF NOT EXISTS bulk_pickup_group_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  group_id UUID NOT NULL REFERENCES bulk_pickup_groups(id) ON DELETE CASCADE,
  pickup_request_id UUID NOT NULL UNIQUE REFERENCES pickup_requests(id) ON DELETE CASCADE,
  stop_order INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 16. pickup_status_history
CREATE TABLE IF NOT EXISTS pickup_status_history (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pickup_request_id UUID NOT NULL REFERENCES pickup_requests(id) ON DELETE CASCADE,
  from_status VARCHAR(40),
  to_status VARCHAR(40) NOT NULL,
  changed_by UUID REFERENCES users(id) ON DELETE SET NULL,
  actor_role VARCHAR(30),
  reason TEXT,
  metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_status_history_pickup ON pickup_status_history(pickup_request_id, created_at);

-- 17. audit_logs
CREATE TABLE IF NOT EXISTS audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  actor_id UUID REFERENCES users(id) ON DELETE SET NULL,
  actor_role VARCHAR(30),
  action VARCHAR(120) NOT NULL,
  entity_type VARCHAR(60) NOT NULL,
  entity_id VARCHAR(80),
  details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  ip_address VARCHAR(64),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_entity ON audit_logs(entity_type, entity_id);

-- 18. request_validation_results
CREATE TABLE IF NOT EXISTS request_validation_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pickup_request_id UUID NOT NULL REFERENCES pickup_requests(id) ON DELETE CASCADE,
  outcome VARCHAR(30) NOT NULL CHECK (outcome IN ('valid', 'needs_review', 'rejected')),
  checks_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  image_predicted_label VARCHAR(120),
  image_confidence NUMERIC(5,4),
  duplicate_image_detected BOOLEAN NOT NULL DEFAULT FALSE,
  duplicate_request_detected BOOLEAN NOT NULL DEFAULT FALSE,
  summary TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_validation_pickup ON request_validation_results(pickup_request_id);

-- 19. background_jobs (Database-backed persistent job queue)
CREATE TABLE IF NOT EXISTS background_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_type VARCHAR(60) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL UNIQUE,
  payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  status VARCHAR(30) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'processing', 'completed', 'failed')),
  attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  last_error TEXT,
  locked_by VARCHAR(100),
  locked_at TIMESTAMPTZ,
  run_after TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_jobs_claim ON background_jobs(status, run_after);

-- 20. trusted_contacts (Collector safety contacts)
CREATE TABLE IF NOT EXISTS trusted_contacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name VARCHAR(120) NOT NULL,
  relationship VARCHAR(60),
  phone VARCHAR(30) NOT NULL,
  email VARCHAR(255),
  is_primary BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_trusted_contacts_user ON trusted_contacts(user_id);

-- Apply updated_at triggers
DO $$
DECLARE
  tbl TEXT;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'organizations', 'users', 'collector_profiles', 'recycler_profiles',
    'pickup_requests', 'items', 'assignments', 'handovers', 'certificates',
    'complaints', 'alerts', 'bulk_pickup_groups', 'background_jobs', 'trusted_contacts'
  ] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%s_updated_at ON %I;', tbl, tbl);
    EXECUTE format('CREATE TRIGGER trg_%s_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at();', tbl, tbl);
  END LOOP;
END $$;
