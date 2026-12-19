BEGIN;
ALTER TABLE shop_accounts ADD COLUMN google_subject text;
CREATE UNIQUE INDEX unique_google_identity ON shop_accounts(service_login, google_subject)
    WHERE google_subject IS NOT NULL;
DO $$
DECLARE
    login_name text;
BEGIN
    FOR login_name IN SELECT DISTINCT r.rolname FROM pg_roles r
        JOIN memberships m ON m.principal=r.rolname
        WHERE m.access_level='owner' AND r.rolname ~ '^pilot_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT UPDATE(google_subject) ON shop_accounts TO %I',login_name);
    END LOOP;
END $$;
COMMIT;
