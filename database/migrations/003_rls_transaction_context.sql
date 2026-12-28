-- =============================================================================
-- EcoTrace - Transaction-Local RLS Context & Restricted App Role (003_rls_transaction_context.sql)
-- =============================================================================
-- PURPOSE:
--   1. Creates a restricted NOLOGIN role `ecotrace_app` with NOBYPASSRLS so FastAPI
--      transactions cannot bypass PostgreSQL Row Level Security when switched via
--      `SET LOCAL ROLE ecotrace_app`.
--   2. Updates `current_ecotrace_user_id()` and `current_ecotrace_role()` to read
--      transaction-local GUC settings (`app.current_user_id` / `app.current_user_role`)
--      set via `set_config(..., true)` and fall back to Supabase `auth.uid()`.
--   3. Updates `users_select_own_or_admin` and `users_update_own_safe` so both
--      custom EcoTrace JWT users and Supabase Auth users resolve via
--      `public.current_ecotrace_user_id()`.
--
-- SAFETY:
--   - All `set_config(..., true)` and `SET LOCAL ROLE` settings are strictly
--     transaction-scoped and reset automatically on COMMIT/ROLLBACK across pooled
--     connections (QueuePool / PgBouncer).
--   - Review and apply explicitly on Supabase SQL Editor before enabling
--     `ENFORCE_DB_RLS=true` on the backend.
-- =============================================================================

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ecotrace_app') THEN
    CREATE ROLE ecotrace_app NOLOGIN NOBYPASSRLS;
  END IF;
END $$;

GRANT USAGE ON SCHEMA public TO ecotrace_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ecotrace_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ecotrace_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ecotrace_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO ecotrace_app;

-- Allow backend `postgres` role (connection pool owner) to switch into `ecotrace_app` via SET LOCAL ROLE
GRANT ecotrace_app TO postgres;

-- Update helper functions to read transaction-local settings first, then auth.uid()
CREATE OR REPLACE FUNCTION public.current_ecotrace_user_id()
RETURNS UUID AS $$
  SELECT COALESCE(
    NULLIF(current_setting('app.current_user_id', true), '')::uuid,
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

-- Ensure custom EcoTrace JWT users (whose auth_user_id may be NULL) also match own user row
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
