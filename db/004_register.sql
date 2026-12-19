-- Existing pilot roles need permission to update the stock projection at checkout.
DO $$
DECLARE
    login_name text;
BEGIN
    FOR login_name IN
        SELECT DISTINCT r.rolname FROM pg_roles r
        JOIN memberships m ON m.principal = r.rolname
        WHERE m.access_level = 'owner' AND r.rolname ~ '^pilot_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT UPDATE(stock) ON products TO %I', login_name);
    END LOOP;
END $$;
