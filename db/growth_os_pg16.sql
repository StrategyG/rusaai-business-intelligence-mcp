-- RusaAI Growth OS v1 — PostgreSQL 16, zero-float money, RLS tenant isolation.
-- Target schema for cloud deployment; not yet run against a live PG16 here.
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
CREATE POLICY tenant_isolation ON growth_datasets
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''));
CREATE POLICY tenant_isolation ON growth_orders
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''));
CREATE POLICY tenant_isolation ON growth_audit
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), ''));
-- Audit append-only for the application role (adjust role name at deploy).
REVOKE UPDATE, DELETE ON growth_audit FROM PUBLIC;
