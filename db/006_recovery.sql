BEGIN;
ALTER TABLE shop_accounts ADD COLUMN recovery_hash text,
    ADD COLUMN credential_version bigint NOT NULL DEFAULT 0;
DO $$
DECLARE
    login_name text;
BEGIN
    FOR login_name IN SELECT DISTINCT r.rolname FROM pg_roles r
        JOIN memberships m ON m.principal=r.rolname
        WHERE m.access_level='owner' AND r.rolname ~ '^pilot_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT UPDATE(password_hash,recovery_hash,credential_version) ON shop_accounts TO %I',login_name);
    END LOOP;
END $$;
COMMIT;
