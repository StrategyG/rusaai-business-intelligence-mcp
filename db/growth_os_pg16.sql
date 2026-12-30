-- RusaAI Growth OS v1 — PostgreSQL 16, zero-float money, RLS tenant isolation.
-- Run as the migration owner. The application login inherits growth_os_app.
BEGIN;
CREATE TABLE IF NOT EXISTS growth_tenants (
    tenant_id TEXT PRIMARY KEY CHECK (tenant_id <> ''),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS growth_datasets (
    dataset_ref TEXT NOT NULL,
    tenant_id TEXT NOT NULL REFERENCES growth_tenants(tenant_id),
    sha256 TEXT NOT NULL,
    row_count INTEGER NOT NULL CHECK (row_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, dataset_ref)
);
-- Existing metadata-only rows retain a NULL payload.
ALTER TABLE growth_datasets ADD COLUMN IF NOT EXISTS csv_payload TEXT;
CREATE TABLE IF NOT EXISTS growth_orders (
    tenant_id TEXT NOT NULL REFERENCES growth_tenants(tenant_id),
    order_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN
        ('pending','completed','cancelled','returned','approved','settled')),
    gross_revenue NUMERIC(18,2) NOT NULL DEFAULT 0,
    net_revenue NUMERIC(18,2) NOT NULL DEFAULT 0,
    net_contribution NUMERIC(18,2) NOT NULL DEFAULT 0,
    settled_commission NUMERIC(18,2) NOT NULL DEFAULT 0,
    cohort_month DATE NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
CREATE TABLE IF NOT EXISTS growth_audit (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL CHECK (tenant_id <> '') REFERENCES growth_tenants(tenant_id),
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    detail JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE growth_datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE growth_datasets FORCE ROW LEVEL SECURITY;
ALTER TABLE growth_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE growth_orders FORCE ROW LEVEL SECURITY;
ALTER TABLE growth_audit ENABLE ROW LEVEL SECURITY;
ALTER TABLE growth_audit FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON growth_datasets;
CREATE POLICY tenant_isolation ON growth_datasets
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''));
DROP POLICY IF EXISTS tenant_isolation ON growth_orders;
CREATE POLICY tenant_isolation ON growth_orders
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''));
DROP POLICY IF EXISTS tenant_isolation ON growth_audit;
CREATE POLICY tenant_isolation ON growth_audit
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''));
-- Provision a privilege role separately from deployment-specific credentials.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'growth_os_app') THEN
        CREATE ROLE growth_os_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOREPLICATION NOBYPASSRLS;
    END IF;
END
$$;
REVOKE ALL ON growth_tenants, growth_datasets, growth_orders, growth_audit
    FROM PUBLIC, growth_os_app;
GRANT SELECT, INSERT, UPDATE ON growth_datasets, growth_orders TO growth_os_app;
GRANT INSERT ON growth_audit TO growth_os_app;
COMMIT;
