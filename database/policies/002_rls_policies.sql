-- =============================================================================
-- EcoTrace - Supabase Row Level Security (RLS) Policies (002_rls_policies.sql)
-- =============================================================================
-- Idempotent & recursion-safe RLS policies enforcing least-privilege isolation.
-- FastAPI service-role accesses DB ONLY after validating JWT + role + ownership.
-- =============================================================================

-- Helper functions (SECURITY DEFINER avoids recursive RLS lookup on public.users)
CREATE OR REPLACE FUNCTION public.current_ecotrace_user_id()
RETURNS UUID AS $$
  SELECT id FROM public.users WHERE auth_user_id = auth.uid() LIMIT 1;
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION public.current_ecotrace_role()
RETURNS TEXT AS $$
  SELECT role FROM public.users WHERE auth_user_id = auth.uid() LIMIT 1;
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN AS $$
  SELECT COALESCE(public.current_ecotrace_role() = 'admin', FALSE);
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

-- Enable RLS on all 20 tables
ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE collector_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE recycler_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE pickup_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE items ENABLE ROW LEVEL SECURITY;
ALTER TABLE assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE trip_locations ENABLE ROW LEVEL SECURITY;
ALTER TABLE handovers ENABLE ROW LEVEL SECURITY;
ALTER TABLE certificates ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaints ENABLE ROW LEVEL SECURITY;
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE bulk_pickup_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE bulk_pickup_group_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE pickup_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE request_validation_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE background_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE trusted_contacts ENABLE ROW LEVEL SECURITY;

-- Drop existing policies so script can be re-run safely
DO $$
DECLARE
  pol RECORD;
BEGIN
  FOR pol IN
    SELECT schemaname, tablename, policyname
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename IN (
        'organizations', 'users', 'collector_profiles', 'recycler_profiles',
        'pickup_requests', 'items', 'assignments', 'trip_locations', 'handovers',
        'certificates', 'complaints', 'alerts', 'notifications',
        'bulk_pickup_groups', 'bulk_pickup_group_members', 'pickup_status_history',
        'audit_logs', 'request_validation_results', 'background_jobs', 'trusted_contacts'
      )
  LOOP
    EXECUTE format('DROP POLICY IF EXISTS %I ON %I.%I;', pol.policyname, pol.schemaname, pol.tablename);
  END LOOP;
END $$;

-- users: read/update own safe fields (role locked via SECURITY DEFINER helper); admins all
CREATE POLICY users_select_own_or_admin ON users
  FOR SELECT USING (auth_user_id = auth.uid() OR public.is_admin());
CREATE POLICY users_update_own_safe ON users
  FOR UPDATE USING (auth_user_id = auth.uid())
  WITH CHECK (
    auth_user_id = auth.uid()
    AND role = public.current_ecotrace_role()
  );
CREATE POLICY users_admin_all ON users
  FOR ALL USING (public.is_admin());

-- organizations: authenticated read verified, admin write
CREATE POLICY orgs_read ON organizations FOR SELECT USING (is_verified = TRUE OR public.is_admin());
CREATE POLICY orgs_admin_write ON organizations FOR ALL USING (public.is_admin());

-- collector_profiles
CREATE POLICY collector_profiles_own_or_admin ON collector_profiles
  FOR SELECT USING (user_id = public.current_ecotrace_user_id() OR public.is_admin());
CREATE POLICY collector_profiles_update_own ON collector_profiles
  FOR UPDATE USING (user_id = public.current_ecotrace_user_id());
CREATE POLICY collector_profiles_admin_all ON collector_profiles
  FOR ALL USING (public.is_admin());

-- recycler_profiles
CREATE POLICY recycler_profiles_own_or_admin ON recycler_profiles
  FOR SELECT USING (user_id = public.current_ecotrace_user_id() OR public.is_admin());
CREATE POLICY recycler_profiles_admin_all ON recycler_profiles
  FOR ALL USING (public.is_admin());

-- pickup_requests
CREATE POLICY pickups_customer_own ON pickup_requests
  FOR SELECT USING (customer_id = public.current_ecotrace_user_id());
CREATE POLICY pickups_customer_insert ON pickup_requests
  FOR INSERT WITH CHECK (customer_id = public.current_ecotrace_user_id());
CREATE POLICY pickups_collector_assigned ON pickup_requests
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM assignments a
      WHERE a.pickup_request_id = pickup_requests.id
        AND a.collector_id = public.current_ecotrace_user_id()
    )
  );
CREATE POLICY pickups_recycler_assigned ON pickup_requests
  FOR SELECT USING (
    assigned_recycler_id IN (
      SELECT rp.id FROM recycler_profiles rp WHERE rp.user_id = public.current_ecotrace_user_id()
    )
  );
CREATE POLICY pickups_admin_all ON pickup_requests FOR ALL USING (public.is_admin());

-- items (public passport served strictly via redacted FastAPI endpoint)
CREATE POLICY items_read_scoped ON items
  FOR SELECT USING (
    public.is_admin()
    OR EXISTS (
      SELECT 1 FROM pickup_requests pr
      WHERE pr.id = items.pickup_request_id
        AND (
          pr.customer_id = public.current_ecotrace_user_id()
          OR EXISTS (
            SELECT 1 FROM assignments a
            WHERE a.pickup_request_id = pr.id AND a.collector_id = public.current_ecotrace_user_id()
          )
          OR pr.assigned_recycler_id IN (
            SELECT rp.id FROM recycler_profiles rp WHERE rp.user_id = public.current_ecotrace_user_id()
          )
        )
    )
  );
CREATE POLICY items_admin_all ON items FOR ALL USING (public.is_admin());

-- assignments
CREATE POLICY assignments_collector_own ON assignments
  FOR SELECT USING (collector_id = public.current_ecotrace_user_id() OR public.is_admin());
CREATE POLICY assignments_admin_all ON assignments FOR ALL USING (public.is_admin());

-- trip_locations
CREATE POLICY trip_locations_collector_insert ON trip_locations
  FOR INSERT WITH CHECK (collector_id = public.current_ecotrace_user_id());
CREATE POLICY trip_locations_read_own_or_admin ON trip_locations
  FOR SELECT USING (collector_id = public.current_ecotrace_user_id() OR public.is_admin());

-- handovers: never expose otp_hash directly to clients
CREATE POLICY handovers_admin_only ON handovers FOR ALL USING (public.is_admin());

-- certificates: customer views VERIFIED only on their own items
CREATE POLICY certs_customer_verified ON certificates
  FOR SELECT USING (
    status = 'verified'
    AND EXISTS (
      SELECT 1 FROM items i
      JOIN pickup_requests pr ON pr.id = i.pickup_request_id
      WHERE i.id = certificates.item_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );
CREATE POLICY certs_recycler_own ON certificates
  FOR SELECT USING (
    recycler_id IN (
      SELECT rp.id FROM recycler_profiles rp WHERE rp.user_id = public.current_ecotrace_user_id()
    )
  );
CREATE POLICY certs_admin_all ON certificates FOR ALL USING (public.is_admin());

-- complaints
CREATE POLICY complaints_own ON complaints
  FOR SELECT USING (reporter_id = public.current_ecotrace_user_id() OR public.is_admin());
CREATE POLICY complaints_insert_own ON complaints
  FOR INSERT WITH CHECK (reporter_id = public.current_ecotrace_user_id());
CREATE POLICY complaints_admin_all ON complaints FOR ALL USING (public.is_admin());

-- alerts
CREATE POLICY alerts_own_or_admin ON alerts
  FOR SELECT USING (user_id = public.current_ecotrace_user_id() OR public.is_admin());
CREATE POLICY alerts_insert_own ON alerts
  FOR INSERT WITH CHECK (user_id = public.current_ecotrace_user_id());
CREATE POLICY alerts_admin_all ON alerts FOR ALL USING (public.is_admin());

-- notifications
CREATE POLICY notifications_own ON notifications
  FOR SELECT USING (user_id = public.current_ecotrace_user_id() OR public.is_admin());
CREATE POLICY notifications_update_own ON notifications
  FOR UPDATE USING (user_id = public.current_ecotrace_user_id());

-- bulk groups (admin only)
CREATE POLICY bulk_groups_admin_only ON bulk_pickup_groups FOR ALL USING (public.is_admin());
CREATE POLICY bulk_members_admin_only ON bulk_pickup_group_members FOR ALL USING (public.is_admin());

-- status history & validation results
CREATE POLICY status_history_scoped ON pickup_status_history
  FOR SELECT USING (
    public.is_admin()
    OR EXISTS (
      SELECT 1 FROM pickup_requests pr
      WHERE pr.id = pickup_status_history.pickup_request_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );
CREATE POLICY validation_results_scoped ON request_validation_results
  FOR SELECT USING (
    public.is_admin()
    OR EXISTS (
      SELECT 1 FROM pickup_requests pr
      WHERE pr.id = request_validation_results.pickup_request_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );

-- audit_logs & background_jobs (admin only)
CREATE POLICY audit_logs_admin_only ON audit_logs FOR ALL USING (public.is_admin());
CREATE POLICY background_jobs_admin_only ON background_jobs FOR ALL USING (public.is_admin());

-- trusted_contacts
CREATE POLICY trusted_contacts_own ON trusted_contacts
  FOR ALL USING (user_id = public.current_ecotrace_user_id() OR public.is_admin());
