-- =============================================================================
-- EcoTrace - Additive User City Column (Migration 004)
-- =============================================================================
-- PURPOSE:
--   Adds an optional `city` column to `public.users` so Customer, Collector,
--   Recycler, and Admin users can store and edit their manually entered city
--   in their profile and during registration.
--
-- SAFETY:
--   - Non-destructive additive DDL (`ADD COLUMN IF NOT EXISTS`).
--   - Existing user rows remain completely untouched (`city` defaults to NULL).
--   - Reversible via `ALTER TABLE public.users DROP COLUMN IF EXISTS city;`.
-- =============================================================================

ALTER TABLE public.users
  ADD COLUMN IF NOT EXISTS city VARCHAR(100);
