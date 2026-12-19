"""Shop sign-in and owner-managed staff accounts for the local pilot."""
import re
import secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from workspace import Workspace

hasher = PasswordHasher()
identity = ("id::text,store_id::text,username,display_name,role,credential_version,"
            "(google_subject IS NOT NULL) AS google_linked,(password_hash='!') AS google_only")


def label(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 80:
        raise ValueError
    return value.strip()


def credentials(form):
    username = label(form['username']).lower()
    password = form['password']
    if not re.fullmatch(r'[a-z0-9._@+-]{3,64}', username):
        raise ValueError
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise ValueError
    return username, password


class Accounts:
    def __init__(self, installation):
        self.home = installation

    def workspace(self, user):
        return Workspace(self.home.dsn, user['store_id'], self.home.principal)

    def create(self, form, *, owner=None, claim=False):
        username, password = credentials(form)
        display = label(form['display_name'])
        encoded = hasher.hash(password)
        with self.home.connection() as conn:
            if owner:
                if owner['role'] != 'owner':
                    raise PermissionError
                store = owner['store_id']
            elif claim:
                store = self.home.store
                conn.execute("UPDATE workspaces SET revision=1, payload=jsonb_build_object("
                             "'items','[]'::jsonb,'requests','[]'::jsonb,'recent','[]'::jsonb,"
                             "'bills','[]'::jsonb,'shop',jsonb_build_object('name',"
                             "(SELECT name FROM stores WHERE id=%s))) "
                             "WHERE store_id=%s AND payload IS NULL", (store,store))
            else:
                store = conn.execute("SELECT new_shop(%s) AS id",
                                     (label(form['shop']),)).fetchone()['id']
            return conn.execute(f"""INSERT INTO shop_accounts
                (store_id,username,display_name,password_hash,role)
                VALUES (%s,%s,%s,%s,%s) RETURNING {identity}""",
                (store,username,display,encoded,'cashier' if owner else 'owner')).fetchone()

    def authenticate(self, form):
        username, password = credentials(form)
        with self.home.connection() as conn:
            row = conn.execute(f"""SELECT {identity},password_hash FROM shop_accounts
                WHERE username=%s AND enabled""",(username,)).fetchone()
        if not row or row['google_only']:
            raise PermissionError
        try:
            hasher.verify(row.pop('password_hash'),password)
        except VerifyMismatchError:
            raise PermissionError from None
        return row

    def google_login(self, subject, allow_new=False):
        with self.home.connection() as conn:
            user = conn.execute(f"""SELECT {identity},enabled FROM shop_accounts
                WHERE google_subject=%s""",(subject,)).fetchone()
        if not user and allow_new:
            return None
        if not user or not user.pop('enabled'):
            raise PermissionError
        return user

    def google_owner(self, subject, form):
        # The subject comes only from verified, server-side onboarding state.
        # A concurrent signup rolls back the new shop on the unique subject constraint.
        name, display = label(form['shop']), label(form['display_name'])
        with self.home.connection() as conn:
            store = conn.execute("SELECT new_shop(%s) AS id", (name,)).fetchone()['id']
            return conn.execute(f"""INSERT INTO shop_accounts
                (store_id,username,display_name,password_hash,role,google_subject)
                VALUES (%s,%s,%s,'!','owner',%s) RETURNING {identity}""",
                (store,'google_'+secrets.token_hex(12),display,subject)).fetchone()

    def set_google(self, user, password, subject):
        verified = self.authenticate(dict(username=user['username'],password=password))
        if verified != user:
            raise PermissionError
        with self.home.connection() as conn:
            changed = conn.execute("""UPDATE shop_accounts SET google_subject=%s,
                credential_version=credential_version+1
                WHERE id=%s AND enabled AND credential_version=%s""",
                (subject,user['id'],user['credential_version']))
            if not changed.rowcount:
                raise PermissionError

    def issue_recovery(self, user, password):
        verified = self.authenticate(dict(username=user['username'],password=password))
        if verified != user:
            raise PermissionError
        code = secrets.token_urlsafe(24)
        encoded = hasher.hash(code)
        with self.home.connection() as conn:
            result = conn.execute("""UPDATE shop_accounts SET recovery_hash=%s
                WHERE id=%s AND enabled AND credential_version=%s""",
                (encoded,user['id'],user['credential_version']))
            if not result.rowcount:
                raise PermissionError
        return code

    def recover(self, form):
        username, password = credentials(form)
        code = form['code']
        if not isinstance(code,str) or len(code) != 32:
            raise PermissionError
        with self.home.connection() as conn:
            row = conn.execute("""SELECT recovery_hash FROM shop_accounts
                WHERE username=%s AND enabled""",(username,)).fetchone()
            if not row or not row['recovery_hash']:
                raise PermissionError
            try:
                hasher.verify(row['recovery_hash'],code)
            except VerifyMismatchError:
                raise PermissionError from None
            changed = conn.execute(f"""UPDATE shop_accounts SET password_hash=%s,
                recovery_hash=NULL,google_subject=NULL,credential_version=credential_version+1
                WHERE username=%s AND enabled AND recovery_hash=%s RETURNING {identity}""",
                (hasher.hash(password),username,row['recovery_hash'])).fetchone()
            if not changed:
                raise PermissionError
            return changed

    def get(self, account_id):
        with self.home.connection() as conn:
            return conn.execute(f"SELECT {identity} FROM shop_accounts WHERE id=%s AND enabled",
                                (account_id,)).fetchone()

    def staff(self, owner, disable=None):
        if owner['role'] != 'owner':
            raise PermissionError
        with self.home.connection() as conn:
            if disable:
                conn.execute("""UPDATE shop_accounts SET enabled=false
                    WHERE id=%s AND store_id=%s AND role='cashier'""",
                    (disable,owner['store_id']))
            return conn.execute("""SELECT id::text,username,display_name FROM shop_accounts
                WHERE store_id=%s AND enabled AND role='cashier' ORDER BY username""",
                (owner['store_id'],)).fetchall()
