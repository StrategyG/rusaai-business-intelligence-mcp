-- Run after applying the migration twice to a disposable PostgreSQL 16 database.
DO $$
BEGIN
    IF current_setting('server_version_num')::int / 10000 <> 16 THEN
        RAISE EXCEPTION 'PostgreSQL 16 required';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'growth_os_app'
                   AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb
                            OR rolreplication OR rolcanlogin))
       OR EXISTS (SELECT FROM pg_auth_members
                  WHERE member = 'growth_os_app'::regrole)
       OR (SELECT count(*) FROM pg_class
           WHERE oid IN ('growth_datasets'::regclass, 'growth_orders'::regclass,
                         'growth_audit'::regclass)
             AND relowner <> 'growth_os_app'::regrole
             AND relrowsecurity AND relforcerowsecurity) <> 3 THEN
        RAISE EXCEPTION 'Application role or RLS ownership is unsafe';
    END IF;
    RAISE NOTICE 'PASS PG16, least-privilege role, forced RLS';
END
$$;

INSERT INTO growth_tenants (tenant_id) VALUES ('A'), ('B');
INSERT INTO growth_datasets (tenant_id, dataset_ref, sha256, row_count)
    VALUES ('A', 'fixture', 'a', 1), ('B', 'fixture', 'b', 1);
INSERT INTO growth_orders (tenant_id, order_id, status, cohort_month)
    VALUES ('A', 'fixture', 'pending', '2026-01-01'),
           ('B', 'fixture', 'pending', '2026-01-01');

-- Drop admin privileges for all application statements below.
SET ROLE growth_os_app;
BEGIN;
SELECT set_config('app.tenant_id', 'A', true);
DO $$
DECLARE affected integer;
BEGIN
    IF (SELECT array_agg(tenant_id) FROM growth_orders) IS DISTINCT FROM ARRAY['A']
       OR (SELECT array_agg(tenant_id) FROM growth_datasets) IS DISTINCT FROM ARRAY['A'] THEN
        RAISE EXCEPTION 'Tenant A must see exactly its own rows';
    END IF;
    RAISE NOTICE 'PASS tenant A reads own rows only (orders and datasets)';

    UPDATE growth_orders SET status = 'completed' WHERE tenant_id = 'B';
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 0 THEN RAISE EXCEPTION 'Cross-tenant order UPDATE'; END IF;
    UPDATE growth_datasets SET row_count = 2 WHERE tenant_id = 'B';
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 0 THEN RAISE EXCEPTION 'Cross-tenant dataset UPDATE'; END IF;
    UPDATE growth_orders SET status = 'completed' WHERE tenant_id = 'A';
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 1 THEN RAISE EXCEPTION 'Own order UPDATE failed'; END IF;
    RAISE NOTICE 'PASS tenant B UPDATE affects 0 rows, own order UPDATE affects 1';

    BEGIN
        INSERT INTO growth_orders (tenant_id, order_id, status, cohort_month)
            VALUES ('B', 'forbidden', 'pending', '2026-01-01');
        RAISE EXCEPTION 'Cross-tenant order INSERT succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        INSERT INTO growth_datasets (tenant_id, dataset_ref, sha256, row_count)
            VALUES ('B', 'forbidden', 'b', 1);
        RAISE EXCEPTION 'Cross-tenant dataset INSERT succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    INSERT INTO growth_datasets (tenant_id, dataset_ref, sha256, row_count)
        VALUES ('A', 'allowed', 'a', 1);
    INSERT INTO growth_orders (tenant_id, order_id, status, cohort_month)
        VALUES ('A', 'allowed', 'pending', '2026-01-01');
    RAISE NOTICE 'PASS tenant B INSERT denied (42501), own INSERT allowed';

    INSERT INTO growth_audit (tenant_id, actor_id, action) VALUES ('A', 'actor', 'append');
    BEGIN
        INSERT INTO growth_audit (tenant_id, actor_id, action) VALUES ('B', 'actor', 'denied');
        RAISE EXCEPTION 'Cross-tenant audit INSERT succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        UPDATE growth_audit SET action = 'tamper';
        RAISE EXCEPTION 'Audit UPDATE succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        DELETE FROM growth_audit;
        RAISE EXCEPTION 'Audit DELETE succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE 'PASS own audit append allowed, tenant B append and audit UPDATE/DELETE denied (42501)';
END
$$;
COMMIT;

-- Same connection and role, new transaction, deliberately omit tenant context.
BEGIN;
DO $$
DECLARE affected integer;
BEGIN
    IF NULLIF(current_setting('app.tenant_id', true), '') IS NOT NULL
       OR EXISTS (SELECT FROM growth_orders) OR EXISTS (SELECT FROM growth_datasets) THEN
        RAISE EXCEPTION 'Tenant context leaked after COMMIT';
    END IF;
    UPDATE growth_orders SET status = 'completed';
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 0 THEN RAISE EXCEPTION 'Context-free order UPDATE'; END IF;
    UPDATE growth_datasets SET row_count = 2;
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 0 THEN RAISE EXCEPTION 'Context-free dataset UPDATE'; END IF;
    BEGIN
        INSERT INTO growth_audit (tenant_id, actor_id, action) VALUES ('A', 'actor', 'denied');
        RAISE EXCEPTION 'Context-free audit INSERT succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE 'PASS no tenant after COMMIT: 0 rows read or updated, audit INSERT denied (42501)';
END
$$;
ROLLBACK;

RESET ROLE;
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM growth_orders WHERE tenant_id = 'B' AND status = 'pending')
       OR NOT EXISTS (SELECT FROM growth_datasets WHERE tenant_id = 'B' AND row_count = 1)
       OR (SELECT count(*) FROM growth_audit) <> 1
       OR NOT EXISTS (SELECT FROM growth_audit WHERE tenant_id = 'A' AND action = 'append') THEN
        RAISE EXCEPTION 'Unexpected persisted tenant or audit state';
    END IF;
    RAISE NOTICE 'PASS persisted tenant B rows unchanged and audit event intact';
END
$$;
