BEGIN;
-- A versioned workspace preserves the existing receipt and profile format.
-- Project active items into products in the same transaction for live reads.
CREATE TABLE workspaces (
    store_id uuid PRIMARY KEY REFERENCES stores,
    revision bigint NOT NULL DEFAULT 0,
    payload jsonb CHECK (jsonb_typeof(payload) = 'object')
);
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
CREATE POLICY owner_workspace ON workspaces FOR ALL USING (
    EXISTS (SELECT FROM memberships m WHERE m.store_id = workspaces.store_id
            AND m.access_level = 'owner')
);
CREATE POLICY owner_products ON products FOR ALL USING (
    EXISTS (SELECT FROM memberships m WHERE m.store_id = products.store_id
            AND m.access_level = 'owner')
);
ALTER TABLE products ADD COLUMN best_before text;
COMMIT;
