-- RLS Enforcement Migration
--
-- This migration enables FORCE ROW LEVEL SECURITY on all tables.
-- Run this AFTER add_rls_policies.sql and thorough testing in staging.
--
-- FORCE means even table owners (superusers) are subject to RLS policies.
-- This provides defense-in-depth against application bugs.
--
-- WARNING: After running this, all queries MUST have app.current_org_id set
-- or app.is_service_account=true, or they will return no rows for
-- RLS-protected tables.

-- ============================================================================
-- Enable FORCE on all RLS-enabled tables
-- ============================================================================

ALTER TABLE users FORCE ROW LEVEL SECURITY;
-- templates: removed - table no longer exists in the schema
-- resources: removed - table no longer exists in the schema
ALTER TABLE workflows FORCE ROW LEVEL SECURITY;
ALTER TABLE instances FORCE ROW LEVEL SECURITY;
ALTER TABLE provider_credentials FORCE ROW LEVEL SECURITY;
ALTER TABLE queues FORCE ROW LEVEL SECURITY;
ALTER TABLE queued_jobs FORCE ROW LEVEL SECURITY;
-- webhooks: removed - webhook data lives as columns on the workflows table,
-- which is already RLS-protected. No separate webhooks table exists.
ALTER TABLE notifications FORCE ROW LEVEL SECURITY;
ALTER TABLE notification_channels FORCE ROW LEVEL SECURITY;
ALTER TABLE org_files FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_secrets FORCE ROW LEVEL SECURITY;
ALTER TABLE subscriptions FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_quotas FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_quota_overrides FORCE ROW LEVEL SECURITY;
ALTER TABLE usage_records FORCE ROW LEVEL SECURITY;
ALTER TABLE billing_transactions FORCE ROW LEVEL SECURITY;
ALTER TABLE run_credits FORCE ROW LEVEL SECURITY;
ALTER TABLE workflow_versions FORCE ROW LEVEL SECURITY;
ALTER TABLE prompts FORCE ROW LEVEL SECURITY;

-- Coverage enumeration (kept in sync with models.py organization_id columns):
-- ENABLE+FORCE: users, workflows, instances, provider_credentials, queues,
--   queued_jobs, notifications, notification_channels, org_files,
--   organization_secrets, workflow_versions, prompts, subscriptions,
--   organization_quotas, organization_quota_overrides, usage_records,
--   billing_transactions, run_credits.
-- ENABLE only: audit_events (writes must land from any posture; visibility
--   policies scope reads).
-- No organization_id, deliberately uncovered: organizations, providers,
--   provider_services, comfyui_workflows, package_versions, workers,
--   worker_join_tokens, worker_enrollments, worker_enrollment_requests,
--   site_content,
--   marketplace_catalogs, oauth_states, system_settings, documentation,
--   billing_settings, billing_plans, provider_events, contact_messages (deployment-wide; the super-admin writes
--   them under service posture and tenants read plans through the public
--   projection),
--   step_executions/iteration_executions (instance-scoped; reached only
--   through RLS-guarded instances).

-- ============================================================================
-- Verification
-- ============================================================================
DO $$
DECLARE
    tbl RECORD;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== RLS Enforcement Status ===';

    FOR tbl IN
        SELECT
            c.relname as tablename,
            c.relrowsecurity as rls_enabled,
            c.relforcerowsecurity as rls_forced
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind = 'r'
          AND c.relrowsecurity = true
        ORDER BY c.relname
    LOOP
        IF tbl.rls_forced THEN
            RAISE NOTICE 'Table: % - RLS ENFORCED', tbl.tablename;
        ELSE
            RAISE NOTICE 'Table: % - RLS enabled but NOT forced (warning)', tbl.tablename;
        END IF;
    END LOOP;

    RAISE NOTICE '';
    RAISE NOTICE 'RLS enforcement complete.';
    RAISE NOTICE 'All queries must now set app.current_org_id or app.is_service_account for protected tables.';
    RAISE NOTICE '';
END $$;
