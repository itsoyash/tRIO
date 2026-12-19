BEGIN;
-- Each installation's PostgreSQL login serves its registered shops.
-- Business roles are separate from this service identity.
CREATE TABLE shop_accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    service_login text NOT NULL DEFAULT session_user,
    store_id uuid NOT NULL,
    username text NOT NULL CHECK (length(username) BETWEEN 3 AND 64),
    display_name text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 80),
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('owner','cashier')),
    enabled boolean NOT NULL DEFAULT true,
    UNIQUE(service_login, username),
    FOREIGN KEY(store_id, service_login) REFERENCES memberships(store_id, principal)
);
CREATE UNIQUE INDEX single_shop_owner ON shop_accounts(store_id) WHERE role='owner';
ALTER TABLE shop_accounts ENABLE ROW LEVEL SECURITY;
CREATE POLICY installation_accounts ON shop_accounts
    USING (service_login = session_user::text);

-- Create only an empty shop for the calling installation, without granting
-- membership administration or database role creation to the web process.
CREATE FUNCTION new_shop(shop_name text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    sid uuid;
BEGIN
    INSERT INTO public.stores(name) VALUES (shop_name) RETURNING id INTO sid;
    INSERT INTO public.memberships VALUES (sid, session_user::text, 'owner');
    INSERT INTO public.workspaces(store_id, revision, payload) VALUES
      (sid, 1, jsonb_build_object('shop',jsonb_build_object('name',shop_name),
          'items',jsonb_build_array(),'requests',jsonb_build_array(),
          'recent',jsonb_build_array(),'bills',jsonb_build_array()));
    RETURN sid;
END $$;
REVOKE ALL ON FUNCTION new_shop(text) FROM PUBLIC;

DO $$
DECLARE
    login_name text;
BEGIN
    FOR login_name IN
        SELECT DISTINCT r.rolname FROM pg_roles r JOIN memberships m ON m.principal=r.rolname
        WHERE m.access_level='owner' AND r.rolname ~ '^pilot_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT SELECT,INSERT,UPDATE(enabled) ON shop_accounts TO %I',login_name);
        EXECUTE format('GRANT EXECUTE ON FUNCTION new_shop(text) TO %I',login_name);
    END LOOP;
END $$;
COMMIT;
