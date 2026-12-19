BEGIN;
ALTER TABLE shop_accounts
    ADD COLUMN branches uuid[] NOT NULL DEFAULT '{}',
    ADD COLUMN can_sell boolean NOT NULL DEFAULT true,
    ADD COLUMN can_stock boolean NOT NULL DEFAULT false,
    ADD CONSTRAINT owner_branches CHECK (role='owner' OR cardinality(branches)=0);
DO $$
DECLARE login_name text;
BEGIN
    FOR login_name IN SELECT DISTINCT r.rolname FROM pg_roles r
        JOIN memberships m ON m.principal=r.rolname
        WHERE m.access_level='owner' AND r.rolname ~ '^pilot_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT UPDATE(branches,store_id,can_sell,can_stock) ON shop_accounts TO %I',login_name);
    END LOOP;
END $$;
COMMIT;
