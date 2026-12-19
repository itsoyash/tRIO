"""Create one Central India pilot, or resume the same deployment after interruption."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

import psycopg
from psycopg.conninfo import make_conninfo
from package import ROOT, package
sys.path.insert(0,str(ROOT/'outputs'))
from create_store import provision

REGION = 'centralindia'
CLI = os.getenv('PASAL_AZ') or shutil.which('az')
STATE = Path.home()/'.pasal-sathi'/'azure.json'


def az(*args, read=False):
    run = subprocess.run([CLI,*args,'--only-show-errors','-o','json' if read else 'none'],
                         stdout=subprocess.PIPE,text=True,encoding='utf8',check=True)
    if read:
        return json.loads(run.stdout)


def save(data):
    STATE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    temp = STATE.with_suffix('.tmp')
    with temp.open('w',opener=lambda path,flags:os.open(path,flags,0o600)) as f:
        json.dump(data,f)
    temp.replace(STATE)


def send_settings(args, values):
    # Keep credentials out of argv, logs, Git and the deployment ZIP.
    with tempfile.TemporaryDirectory() as folder:
        filename = Path(folder)/'settings.json'
        filename.write_text(json.dumps(values),encoding='utf8')
        az(*args,'@'+str(filename))


def migrate(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS pasal_migrations(filename text PRIMARY KEY)')
    for migration in sorted((ROOT/'db').glob('*.sql')):
        if conn.execute('SELECT 1 FROM pasal_migrations WHERE filename=%s',
                        (migration.name,)).fetchone():
            continue
        script = migration.read_text(encoding='utf-8-sig').strip()
        while script.startswith('--'):
            script = script.partition('\n')[2].lstrip()
        if script.startswith('BEGIN;') and script.endswith('COMMIT;'):
            script = script[6:-7]
        with conn.transaction():
            conn.execute(script)
            conn.execute('INSERT INTO pasal_migrations VALUES (%s)',(migration.name,))


def bootstrap(data, group, db, server):
    if data.get('workspace'):
        return
    # Only open this machine's IPv4 for the database setup window.
    with urlopen('https://api.ipify.org',timeout=12) as response:
        ip = str(ipaddress.IPv4Address(response.read().decode().strip()))
    rule = ['-g',group,'-s',db,'-n','installer']
    az('postgres','flexible-server','firewall-rule','create',*rule,
       '--start-ip-address',ip,'--end-ip-address',ip)
    try:
        admin = make_conninfo(host=server['fullyQualifiedDomainName'],dbname='postgres',
                              user='pasaladmin',password=data['admin'],sslmode='verify-full',
                              sslrootcert='system',connect_timeout=10)
        for attempt in range(24):
            try:
                conn = psycopg.connect(admin,autocommit=True)
                break
            except psycopg.OperationalError:
                if attempt==23:
                    raise
                time.sleep(6)
        with conn:
            migrate(conn)
        data['workspace'] = provision(admin,'Pasal Sathi')
        save(data)
    finally:
        az('postgres','flexible-server','firewall-rule','delete',*rule,'--yes')


def deploy(plan):
    if not CLI:
        raise SystemExit('Set PASAL_AZ to the installed Azure CLI path.')
    account = az('account','show',read=True)
    if account['state']!='Enabled':
        raise SystemExit('Select an enabled subscription.')
    if STATE.exists():
        data = json.loads(STATE.read_text())
        if account['id']!=data['subscription'] or plan!=data['sku']:
            raise SystemExit('Subscription or tier differs from the existing deployment.')
    else:
        data = dict(subscription=account['id'],sku=plan,name='pasal'+secrets.token_hex(5),
                    admin=secrets.token_urlsafe(30)+'Aa9!',invite=secrets.token_urlsafe(18))
        save(data)
    app = data['name']
    group = app+'-rg'
    db = app+'-pg'
    service = ['-g',group,'-n',app]
    print('Deploying',group,'in',REGION,'with',plan,flush=True)
    az('group','create','-n',group,'-l',REGION)
    if not data.get('web'):
        az('appservice','plan','create','-g',group,'-n',app+'-plan','-l',REGION,
           '--is-linux','--sku',plan)
        az('webapp','create',*service,'--plan',app+'-plan','--runtime','PYTHON:3.12')
        az('webapp','update',*service,'--https-only','true')
        az('webapp','config','set',*service,'--startup-file','python pilot.py',
           '--ftps-state','Disabled','--min-tls-version','1.2')
        data['web']=True
        save(data)
    site = az('webapp','show',*service,read=True)
    if not data.get('database'):
        send_settings(['deployment','group','create','-g',group,'-n','postgres',
                       '--template-file',str(ROOT/'deploy'/'postgres.json'),'--parameters'],
                      {'server':{'value':db},'password':{'value':data['admin']}})
        data['database']=True
        save(data)
    server = az('postgres','flexible-server','show','-g',group,'-n',db,read=True)
    if server['backup']['backupRetentionDays']!=7:
        raise SystemExit('Unexpected backup retention. Review the server before continuing.')
    addresses = sorted(set(site['outboundIpAddresses'].split(',')))
    for address in addresses:
        ip = str(ipaddress.IPv4Address(address))
        if ip not in data.setdefault('allowed',[]):
            az('postgres','flexible-server','firewall-rule','create','-g',group,'-s',db,
               '-n','app-'+ip.replace('.','-'),'--start-ip-address',ip,'--end-ip-address',ip)
            data['allowed'].append(ip)
            save(data)
    bootstrap(data,group,db,server)
    send_settings(['webapp','config','appsettings','set',*service,'--settings'],
                  {'SCM_DO_BUILD_DURING_DEPLOYMENT':'true','PASAL_INVITE':data['invite'],
                   'PASAL_WORKSPACE':json.dumps(data['workspace'])})
    with tempfile.TemporaryDirectory() as folder:
        filename = Path(folder)/'app.zip'
        package(filename)
        az('webapp','deploy',*service,'--type','zip','--src-path',str(filename),'--timeout','900000')
    url = 'https://'+site['defaultHostName']
    with urlopen(url,timeout=60) as response:
        if b'Pasal Sathi' not in response.read():
            raise SystemExit('Check app startup in Azure.')
    print('Verified',url,'with 7-day PostgreSQL backup retention.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--sku',choices=['F1','B1'],required=True)
    deploy(parser.parse_args().sku)
