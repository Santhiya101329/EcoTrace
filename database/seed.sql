-- =============================================================================
-- EcoTrace - Development Seed Data (PostgreSQL / Supabase)
-- =============================================================================
-- CLEARLY MARKED FOR LOCAL DEVELOPMENT/TESTING ONLY.
-- Do NOT use weak demo credentials in production deployments.
-- Password hashes are NOT stored here; use Supabase Auth or the backend
-- seed helper to provision local dev accounts securely.
-- =============================================================================

INSERT INTO organizations (id, name, org_type, registration_number, city, address, is_verified)
VALUES
  ('00000000-0000-0000-0000-000000000001', 'EcoTrace Platform Operations', 'platform', 'ET-PLAT-001', 'Chennai', 'Guindy Industrial Estate, Chennai', TRUE),
  ('00000000-0000-0000-0000-000000000002', 'GreenLoop Authorized Recyclers Pvt Ltd', 'recycler', 'TNPCB-EW-2025-041', 'Chennai', 'Ambattur Industrial Estate, Chennai', TRUE),
  ('00000000-0000-0000-0000-000000000003', 'Deccan Circular Recovery Facility', 'recycler', 'KSPCB-EW-2025-019', 'Bengaluru', 'Peenya Phase 2, Bengaluru', TRUE)
ON CONFLICT DO NOTHING;

-- Sample development users (auth_user_id left NULL until linked with Supabase Auth)
INSERT INTO users (id, email, full_name, phone, role, organization_id, is_active, is_approved)
VALUES
  ('10000000-0000-0000-0000-000000000001', 'admin@ecotrace.dev', 'Priya Nair (Dev Admin)', '+919800000001', 'admin', '00000000-0000-0000-0000-000000000001', TRUE, TRUE),
  ('10000000-0000-0000-0000-000000000002', 'collector1@ecotrace.dev', 'Arjun Kumar (Dev Collector)', '+919800000002', 'collector', NULL, TRUE, TRUE),
  ('10000000-0000-0000-0000-000000000003', 'collector2@ecotrace.dev', 'Karthik Raja (Dev Collector)', '+919800000003', 'collector', NULL, TRUE, TRUE),
  ('10000000-0000-0000-0000-000000000004', 'recycler1@ecotrace.dev', 'GreenLoop Facility Ops', '+919800000004', 'recycler', '00000000-0000-0000-0000-000000000002', TRUE, TRUE),
  ('10000000-0000-0000-0000-000000000005', 'customer1@ecotrace.dev', 'Ananya Subramanian (Dev)', '+919800000005', 'customer', NULL, TRUE, TRUE)
ON CONFLICT (email) DO NOTHING;

INSERT INTO collector_profiles (id, user_id, vehicle_type, vehicle_number, service_city, service_area_radius_km, is_available, active_workload, max_capacity, current_latitude, current_longitude)
VALUES
  ('20000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000002', 'ev_van', 'TN-09-EV-2410', 'Chennai', 18.0, TRUE, 1, 8, 13.0604, 80.2496),
  ('20000000-0000-0000-0000-000000000002', '10000000-0000-0000-0000-000000000003', 'cargo_ebike', 'TN-01-EV-1182', 'Chennai', 12.0, TRUE, 0, 5, 13.0827, 80.2707)
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO recycler_profiles (id, user_id, organization_id, facility_name, authorization_license_no, service_city, address, latitude, longitude, accepted_categories, is_authorized)
VALUES
  ('30000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000004', '00000000-0000-0000-0000-000000000002', 'GreenLoop Ambattur Facility', 'TNPCB-EW-2025-041', 'Chennai', 'Plot 42, Ambattur Industrial Estate, Chennai', 13.1143, 80.1548, '["Laptop", "Smartphone", "Tablet", "Monitor", "Television", "Printer", "Battery", "Cables & Accessories", "Small Appliance"]'::jsonb, TRUE)
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO trusted_contacts (user_id, name, relationship, phone, is_primary)
VALUES
  ('10000000-0000-0000-0000-000000000002', 'Meera Kumar', 'Sister', '+919800000099', TRUE)
ON CONFLICT DO NOTHING;
