BEGIN;
ALTER TABLE shop_accounts DROP CONSTRAINT owner_branches,
    ADD COLUMN permissions jsonb NOT NULL DEFAULT '{}'::jsonb;
DO $$
DECLARE login_name text;
BEGIN
    FOR login_name IN SELECT DISTINCT r.rolname FROM pg_roles r
        JOIN memberships m ON m.principal=r.rolname
        WHERE m.access_level='owner' AND r.rolname ~ '^pilot_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT UPDATE(permissions) ON shop_accounts TO %I',login_name);
    END LOOP;
END $$;
COMMIT;
