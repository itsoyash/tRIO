-- Each pilot owner signs into PostgreSQL as its own provisioned login.
-- Bind membership to that login in addition to the transaction's shop context.
CREATE POLICY pilot_login ON memberships AS RESTRICTIVE FOR SELECT
    USING (principal = session_user::text);
