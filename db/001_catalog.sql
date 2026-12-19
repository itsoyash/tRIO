-- Pilot migration. Run as the schema owner, never as the runtime role.
BEGIN;
CREATE TABLE stores (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (btrim(name) <> '')
);
CREATE TABLE memberships (
    store_id uuid NOT NULL REFERENCES stores,
    principal text NOT NULL CHECK (btrim(principal) <> ''),
    access_level text NOT NULL CHECK (access_level IN ('owner','manager','cashier')),
    PRIMARY KEY (store_id, principal)
);
CREATE TABLE products (
    store_id uuid NOT NULL REFERENCES stores,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    sku text CHECK (btrim(sku) <> ''),
    name text NOT NULL CHECK (btrim(name) <> ''),
    nepali text,
    roman text,
    unit text NOT NULL CHECK (btrim(unit) <> ''),
    price_paisa bigint NOT NULL CHECK (price_paisa >= 0),
    stock bigint NOT NULL CHECK (stock >= 0),
    shelf text,
    archived boolean NOT NULL DEFAULT false,
    PRIMARY KEY (store_id, id)
);
CREATE UNIQUE INDEX active_product_sku ON products (store_id, lower(btrim(sku)))
    WHERE NOT archived;

-- The API sets both values transaction-locally after validating the caller.
ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_membership ON memberships FOR SELECT USING (
    principal = current_setting('pasal.principal', true)
    AND store_id::text = current_setting('pasal.store', true)
);
ALTER TABLE stores ENABLE ROW LEVEL SECURITY;
CREATE POLICY member_store ON stores FOR SELECT USING (
    EXISTS (SELECT FROM memberships m WHERE m.store_id = stores.id)
);
ALTER TABLE products ENABLE ROW LEVEL SECURITY;
CREATE POLICY member_catalog ON products FOR SELECT USING (
    NOT archived AND EXISTS (SELECT FROM memberships m WHERE m.store_id = products.store_id)
);
COMMIT;
