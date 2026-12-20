"""Provision an empty, dedicated owner pilot in a migrated PostgreSQL database."""
import os
from pathlib import Path
import secrets
import uuid
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo


def provision(admin, name):
    role = 'pilot_' + uuid.uuid4().hex
    password = secrets.token_urlsafe(32)
    with psycopg.connect(admin) as conn:
        conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(role), sql.Literal(password)))
        for grant in ("SELECT ON stores, memberships",
                      "SELECT,INSERT,UPDATE(display_name,permissions,branches,store_id,can_sell,can_stock,enabled,google_subject,password_hash,recovery_hash,credential_version) ON shop_accounts",
                      "EXECUTE ON FUNCTION new_shop(text)",
                      "SELECT,UPDATE ON workspaces", "SELECT,INSERT,DELETE,UPDATE(stock) ON products"):
            conn.execute(sql.SQL("GRANT " + grant + " TO {}").format(sql.Identifier(role)))
        store = conn.execute("INSERT INTO stores(name) VALUES (%s) RETURNING id",
                             (name,)).fetchone()[0]
        conn.execute("INSERT INTO memberships VALUES (%s,%s,'owner')", (store, role))
        conn.execute("INSERT INTO workspaces(store_id) VALUES (%s)", (store,))
    return dict(dsn=make_conninfo(admin, user=role, password=password),
                store=str(store), principal=role)


if __name__ == '__main__':
    import json
    path = Path(__file__).with_name('.env.pg')
    if path.exists():
        raise SystemExit('Pilot already configured.')
    config = provision(os.environ['PASAL_ADMIN_DSN'], input('New shop name: ').strip())
    with path.open('x', encoding='utf8') as f:
        json.dump(config, f)
    print('Created empty pilot. Keep .env.pg private.')
