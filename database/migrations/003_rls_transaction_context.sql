-- =============================================================================
-- EcoTrace - Transaction-Local RLS Context & Restricted App Role (003_rls_transaction_context.sql)
-- =============================================================================
-- PURPOSE:
--   1. Creates restricted NOLOGIN role `ecotrace_app` with NOBYPASSRLS and
--      least-privilege SQL grants (no DELETE on audit/operational records).
--   2. Updates `current_ecotrace_user_id()` and `current_ecotrace_role()` to read
--      transaction-local GUC settings (`app.current_user_id` / `app.current_user_role`)
--      set via `set_config(..., true)` and fall back to Supabase `auth.uid()`.
--   3. Updates `users` policies for custom EcoTrace JWT users and adds missing
--      role- and ownership-scoped DML policies so Customer, Collector, Recycler,
--      and Admin workflows function properly under `ecotrace_app` without
--      weakening cross-user isolation.
--
-- SAFETY:
--   - Zero data modifications (no INSERT/UPDATE/DELETE/TRUNCATE on user rows).
--   - Fully reversible via `ENFORCE_DB_RLS=false` and `DROP ROLE ecotrace_app`.
-- =============================================================================

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ecotrace_app') THEN
    CREATE ROLE ecotrace_app NOLOGIN NOBYPASSRLS;
  END IF;
END $$;

GRANT USAGE ON SCHEMA public TO ecotrace_app;

-- Reset and apply least-privilege SQL grants for `ecotrace_app`
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ecotrace_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM ecotrace_app;

-- Append-only / telemetry tables: SELECT + INSERT only (never UPDATE/DELETE)
GRANT SELECT, INSERT ON
  public.audit_logs,
  public.pickup_status_history,
  public.request_validation_results,
  public.trip_locations
TO ecotrace_app;

-- Core operational tables: SELECT + INSERT + UPDATE (never DELETE)
GRANT SELECT, INSERT, UPDATE ON
  public.organizations,
  public.users,
  public.collector_profiles,
  public.recycler_profiles,
  public.pickup_requests,
  public.items,
  public.assignments,
  public.handovers,
  public.certificates,
  public.complaints,
  public.alerts,
  public.notifications,
  public.bulk_pickup_groups,
  public.background_jobs
TO ecotrace_app;

-- Deletable user-managed / admin-managed link tables
GRANT SELECT, INSERT, UPDATE, DELETE ON
  public.trusted_contacts,
  public.bulk_pickup_group_members
TO ecotrace_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ecotrace_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE ON TABLES TO ecotrace_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO ecotrace_app;

-- Allow backend `postgres` role (connection pool owner) to switch into `ecotrace_app` via SET LOCAL ROLE
GRANT ecotrace_app TO postgres;

-- Update helper functions to read transaction-local settings first, then auth.uid()
CREATE OR REPLACE FUNCTION public.current_ecotrace_user_id()
RETURNS UUID AS $$
  SELECT COALESCE(
    CASE
      WHEN NULLIF(current_setting('app.current_user_id', true), '') ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
      THEN NULLIF(current_setting('app.current_user_id', true), '')::uuid
      ELSE NULL
    END,
    (SELECT id FROM public.users WHERE auth_user_id = auth.uid() LIMIT 1)
  );
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION public.current_ecotrace_role()
RETURNS TEXT AS $$
  SELECT COALESCE(
    NULLIF(current_setting('app.current_user_role', true), ''),
    (SELECT role FROM public.users WHERE auth_user_id = auth.uid() LIMIT 1)
  );
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

-- 1. users: match custom EcoTrace JWT users as well as auth.uid()
DROP POLICY IF EXISTS users_select_own_or_admin ON public.users;
CREATE POLICY users_select_own_or_admin ON public.users
  FOR SELECT USING (
    id = public.current_ecotrace_user_id()
    OR auth_user_id = auth.uid()
    OR public.is_admin()
  );

DROP POLICY IF EXISTS users_update_own_safe ON public.users;
CREATE POLICY users_update_own_safe ON public.users
  FOR UPDATE USING (
    id = public.current_ecotrace_user_id()
    OR auth_user_id = auth.uid()
  )
  WITH CHECK (
    (id = public.current_ecotrace_user_id() OR auth_user_id = auth.uid())
    AND role = public.current_ecotrace_role()
  );

-- 2. recycler_profiles: authorized recyclers are readable for assignment matching
DROP POLICY IF EXISTS recycler_profiles_read_authorized ON public.recycler_profiles;
CREATE POLICY recycler_profiles_read_authorized ON public.recycler_profiles
  FOR SELECT USING (is_authorized = TRUE);

-- 3. pickup_requests: scoped UPDATE policies for customer cancel, collector trip/collection, recycler receipt/processing
DROP POLICY IF EXISTS pickups_customer_update_own ON public.pickup_requests;
CREATE POLICY pickups_customer_update_own ON public.pickup_requests
  FOR UPDATE USING (customer_id = public.current_ecotrace_user_id())
  WITH CHECK (customer_id = public.current_ecotrace_user_id());

DROP POLICY IF EXISTS pickups_collector_update_assigned ON public.pickup_requests;
CREATE POLICY pickups_collector_update_assigned ON public.pickup_requests
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM public.assignments a
      WHERE a.pickup_request_id = pickup_requests.id
        AND a.collector_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS pickups_recycler_update_assigned ON public.pickup_requests;
CREATE POLICY pickups_recycler_update_assigned ON public.pickup_requests
  FOR UPDATE USING (
    assigned_recycler_id IN (
      SELECT rp.id FROM public.recycler_profiles rp
      WHERE rp.user_id = public.current_ecotrace_user_id()
    )
  );

-- 4. items: customer insert on own pickup; collector & recycler update on assigned pickups
DROP POLICY IF EXISTS items_customer_insert_own ON public.items;
CREATE POLICY items_customer_insert_own ON public.items
  FOR INSERT WITH CHECK (
    EXISTS (
      SELECT 1 FROM public.pickup_requests pr
      WHERE pr.id = items.pickup_request_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS items_collector_update_assigned ON public.items;
CREATE POLICY items_collector_update_assigned ON public.items
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM public.assignments a
      WHERE a.pickup_request_id = items.pickup_request_id
        AND a.collector_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS items_recycler_update_assigned ON public.items;
CREATE POLICY items_recycler_update_assigned ON public.items
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM public.pickup_requests pr
      JOIN public.recycler_profiles rp ON rp.id = pr.assigned_recycler_id
      WHERE pr.id = items.pickup_request_id
        AND rp.user_id = public.current_ecotrace_user_id()
    )
  );

-- 5. assignments: customer read own pickup assignments; collector update own assignments
DROP POLICY IF EXISTS assignments_customer_read_own ON public.assignments;
CREATE POLICY assignments_customer_read_own ON public.assignments
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM public.pickup_requests pr
      WHERE pr.id = assignments.pickup_request_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS assignments_collector_update_own ON public.assignments;
CREATE POLICY assignments_collector_update_own ON public.assignments
  FOR UPDATE USING (collector_id = public.current_ecotrace_user_id())
  WITH CHECK (collector_id = public.current_ecotrace_user_id());

-- 6. handovers: customer generate OTP on own pickup; collector arrival/verify/complete on own assignments
DROP POLICY IF EXISTS handovers_customer_select_own ON public.handovers;
CREATE POLICY handovers_customer_select_own ON public.handovers
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM public.pickup_requests pr
      WHERE pr.id = handovers.pickup_request_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS handovers_customer_update_own ON public.handovers;
CREATE POLICY handovers_customer_update_own ON public.handovers
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM public.pickup_requests pr
      WHERE pr.id = handovers.pickup_request_id
        AND pr.customer_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS handovers_collector_select_own ON public.handovers;
CREATE POLICY handovers_collector_select_own ON public.handovers
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM public.assignments a
      WHERE a.id = handovers.assignment_id
        AND a.collector_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS handovers_collector_insert_own ON public.handovers;
CREATE POLICY handovers_collector_insert_own ON public.handovers
  FOR INSERT WITH CHECK (
    EXISTS (
      SELECT 1 FROM public.assignments a
      WHERE a.id = handovers.assignment_id
        AND a.collector_id = public.current_ecotrace_user_id()
    )
  );

DROP POLICY IF EXISTS handovers_collector_update_own ON public.handovers;
CREATE POLICY handovers_collector_update_own ON public.handovers
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM public.assignments a
      WHERE a.id = handovers.assignment_id
        AND a.collector_id = public.current_ecotrace_user_id()
    )
  );

-- 7. certificates: recycler can insert ONLY pending_verification certificates for own facility (cannot self-verify)
DROP POLICY IF EXISTS certs_recycler_insert_own ON public.certificates;
CREATE POLICY certs_recycler_insert_own ON public.certificates
  FOR INSERT WITH CHECK (
    status = 'pending_verification'
    AND recycler_id IN (
      SELECT rp.id FROM public.recycler_profiles rp
      WHERE rp.user_id = public.current_ecotrace_user_id()
    )
  );

-- 8. pickup_status_history: scoped SELECT (customer, assigned collector/recycler, admin) + actor INSERT
DROP POLICY IF EXISTS status_history_scoped ON public.pickup_status_history;
CREATE POLICY status_history_scoped ON public.pickup_status_history
  FOR SELECT USING (
    public.is_admin()
    OR EXISTS (
      SELECT 1 FROM public.pickup_requests pr
      WHERE pr.id = pickup_status_history.pickup_request_id
        AND (
          pr.customer_id = public.current_ecotrace_user_id()
          OR EXISTS (
            SELECT 1 FROM public.assignments a
            WHERE a.pickup_request_id = pr.id
              AND a.collector_id = public.current_ecotrace_user_id()
          )
          OR pr.assigned_recycler_id IN (
            SELECT rp.id FROM public.recycler_profiles rp
            WHERE rp.user_id = public.current_ecotrace_user_id()
          )
        )
    )
  );

DROP POLICY IF EXISTS status_history_insert_actor ON public.pickup_status_history;
CREATE POLICY status_history_insert_actor ON public.pickup_status_history
  FOR INSERT WITH CHECK (
    changed_by = public.current_ecotrace_user_id()
    OR public.is_admin()
  );

-- 9. audit_logs: append-only actor INSERT (SELECT/admin audit stays admin-only; DELETE not granted to ecotrace_app)
DROP POLICY IF EXISTS audit_logs_insert_actor ON public.audit_logs;
CREATE POLICY audit_logs_insert_actor ON public.audit_logs
  FOR INSERT WITH CHECK (
    actor_id = public.current_ecotrace_user_id()
    OR public.is_admin()
  );

-- 10. notifications: authenticated workflow INSERT + admin full access
DROP POLICY IF EXISTS notifications_insert_auth ON public.notifications;
CREATE POLICY notifications_insert_auth ON public.notifications
  FOR INSERT WITH CHECK (public.current_ecotrace_user_id() IS NOT NULL);

DROP POLICY IF EXISTS notifications_admin_all ON public.notifications;
CREATE POLICY notifications_admin_all ON public.notifications
  FOR ALL USING (public.is_admin());
