"""Shop sign-in and owner-managed staff accounts for the local pilot."""
import re
import secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from workspace import Workspace
from psycopg.types.json import Jsonb

hasher = PasswordHasher()
identity = ("id::text,store_id::text,username,display_name,role,credential_version,permissions,branches::text[] AS branches,can_sell,can_stock,"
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


def staff_rights(form,owner,store,preset='cashier'):
    branches=form.get('branches',[])
    if not isinstance(branches,list) or any(x not in [owner['store_id'],*owner['branches']] for x in branches):
        raise PermissionError
    rights=form.get('permissions',dict(price=True,discount=True,rates=True) if preset=='manager' else {})
    sell=form.get('can_sell',preset!='stock')
    stock=form.get('can_stock',preset!='cashier')
    if (not isinstance(rights,dict) or set(rights)-{'price','discount','rates','void'} or
        any(type(v) is not bool for v in [sell,stock,*rights.values()]) or
        (not sell and (rights.get('discount') or rights.get('void'))) or
        (form.get('enabled',True) and not (sell or stock or rights.get('price') or rights.get('rates')))):
        raise ValueError
    return sell,stock,Jsonb(rights),list(dict.fromkeys(b for b in branches if b!=store))


class Accounts:
    def __init__(self, installation):
        self.home = installation

    def workspace(self, user):
        return Workspace(self.home.dsn, user['store_id'], self.home.principal)

    def create(self, form, *, owner=None, claim=False, branch=None):
        username, password = credentials(form)
        display = label(form['display_name'])
        encoded = hasher.hash(password)
        with self.home.connection() as conn:
            if owner:
                if owner['role'] != 'owner':
                    raise PermissionError
                store = branch or owner['store_id']
                if store not in [owner['store_id'], *owner['branches']]:
                    raise PermissionError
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
            preset = form.get('preset','cashier') if owner else 'cashier'
            if preset not in ('cashier','manager','stock'):
                raise ValueError
            created = conn.execute(f"""INSERT INTO shop_accounts
                (store_id,username,display_name,password_hash,role)
                VALUES (%s,%s,%s,%s,%s) RETURNING {identity}""",
                (store,username,display,encoded,'cashier' if owner else 'owner')).fetchone()

            if owner:
                sell,stock,rights,branches = staff_rights(form,owner,store,preset)
                created = conn.execute(f"""UPDATE shop_accounts SET can_sell=%s,can_stock=%s,permissions=%s,branches=%s::uuid[]
                    WHERE id=%s RETURNING {identity}""",(sell,stock,rights,branches,created['id'])).fetchone()
            return created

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

    def rename(self, user, name):
        with self.home.connection() as conn:
            row = conn.execute('''UPDATE shop_accounts SET display_name=%s
                WHERE id=%s AND enabled AND credential_version=%s RETURNING display_name''',
                (label(name), user['id'], user['credential_version'])).fetchone()
            if not row:
                raise PermissionError
            return row

    def report(self, user, active, days, recent, scope='current', name=''):
        owner = self.get(user['id'])
        if not owner or owner['role']!='owner' or owner['credential_version']!=user['credential_version']:
            raise PermissionError
        if active not in [owner['store_id'], *owner['branches']]:
            raise PermissionError
        if scope=='current':
            return self.workspace({'store_id':active}).report(days,recent)
        stores = self.store_names(owner)
        if scope=='named':
            matches = [s for s in stores if s['name'].strip().casefold()==name.strip().casefold()]
            if len(matches)!=1:
                return {'error':'Choose an exact, unique shop name','stores':[s['name'] for s in stores]}
            return self.workspace({'store_id':matches[0]['id']}).report(days,[])
        if scope!='all':
            raise ValueError
        from collections import Counter
        sold = Counter()
        rows = []
        for s in stores:
            data = self.workspace({'store_id':s['id']}).report(days,[],sold)
            rows.append({k:data[k] for k in ('shop','sales_npr','gross_profit_npr','units_missing_cost',
                         'bills','units','out_of_stock','low_count','stock_units','products','pending','discounts_npr','top_sellers','low_stock','sold_out_items')})
        totals = {k:sum(x[k] for x in rows) for k in ('bills','units','out_of_stock','low_count','stock_units','products','pending','units_missing_cost')}
        for k in ('sales_npr','gross_profit_npr','discounts_npr'):
            totals[k] = None if any(x[k] is None for x in rows) else sum(round(x[k]*100) for x in rows)/100
        return dict(totals,days=days,scope='all',stores=rows,top_sellers=sold.most_common(5))

    def store_names(self, user):
        # Membership policies expose one store per transaction context.
        rows = []
        with self.home.connection() as conn:
            for store in [user['store_id'], *user['branches']]:
                conn.execute("SELECT set_config('pasal.store',%s,true)", (store,))
                row = conn.execute('''SELECT store_id::text AS id,
                    COALESCE(NULLIF(payload->'shop'->>'name',''),left(store_id::text,8)) AS name
                    FROM workspaces WHERE store_id=%s''', (store,)).fetchone()
                if row:
                    rows.append(row)
        return rows

    def get(self, account_id):
        with self.home.connection() as conn:
            return conn.execute(f"SELECT {identity} FROM shop_accounts WHERE id=%s AND enabled",
                                (account_id,)).fetchone()

    def staff(self, owner, disable=None, branch=None):
        if owner['role'] != 'owner':
            raise PermissionError
        store = branch or owner['store_id']
        if store not in [owner['store_id'], *owner['branches']]:
            raise PermissionError
        with self.home.connection() as conn:
            if disable:
                conn.execute("""UPDATE shop_accounts SET enabled=false,credential_version=credential_version+1
                    WHERE id=%s AND store_id=%s AND role='cashier'""",
                    (disable,store))
            return conn.execute("""SELECT id::text,username,display_name FROM shop_accounts
                WHERE store_id=%s AND enabled AND role='cashier' ORDER BY username""",
                (store,)).fetchall()

    def add_branch(self, user, name):
        if user['role'] != 'owner':
            raise PermissionError
        with self.home.connection() as conn:
            branch = conn.execute("SELECT new_shop(%s) AS id",(label(name),)).fetchone()['id']
            row = conn.execute("""UPDATE shop_accounts SET branches=array_append(branches,%s)
                WHERE id=%s AND role='owner' AND enabled RETURNING id""",(branch,user['id'])).fetchone()
            if not row:
                raise PermissionError
            return str(branch)

    def team_access(self, owner, form):
        if owner['role'] != 'owner':
            raise PermissionError
        stores = [owner['store_id'], *owner['branches']]
        with self.home.connection() as conn:
            if form:
                target = form['id']
                if form.get('action') == 'reset':
                    code = secrets.token_urlsafe(24)
                    result = conn.execute("""UPDATE shop_accounts SET recovery_hash=%s,
                        credential_version=credential_version+1, password_hash='!', google_subject=NULL
                        WHERE id=%s AND role='cashier' AND enabled AND store_id=ANY(%s::uuid[])""",
                        (hasher.hash(code),target,stores))
                    if not result.rowcount:
                        raise PermissionError
                    return {'code':code}
                dest = form['store_id']
                if dest not in stores:
                    raise PermissionError
                flags = staff_rights(form,owner,dest)
                if type(form['enabled']) is not bool:
                    raise ValueError
                result = conn.execute("""UPDATE shop_accounts SET store_id=%s,can_sell=%s,
                    can_stock=%s,permissions=%s,branches=%s::uuid[],enabled=%s,credential_version=credential_version+1
                    WHERE id=%s AND role='cashier' AND store_id=ANY(%s::uuid[])""",
                    (dest,*flags,form['enabled'],target,stores))
                if not result.rowcount:
                    raise PermissionError
            return conn.execute("""SELECT id::text,store_id::text,display_name,username,
                enabled,can_stock,can_sell,permissions,branches::text[] AS branches FROM shop_accounts
                WHERE role='cashier' AND store_id=ANY(%s::uuid[]) ORDER BY display_name""",
                (stores,)).fetchall()

    def change_password(self, user, form):
        if self.authenticate(dict(username=user['username'],password=form['current'])) != user:
            raise PermissionError
        _, password = credentials(dict(username=user['username'],password=form['password']))
        with self.home.connection() as conn:
            if not conn.execute("""UPDATE shop_accounts SET password_hash=%s,recovery_hash=NULL,
                    credential_version=credential_version+1 WHERE id=%s AND credential_version=%s AND enabled""",
                    (hasher.hash(password),user['id'],user['credential_version'])).rowcount:
                raise PermissionError
