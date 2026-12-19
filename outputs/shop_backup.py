"""Offline backup utility for the local shop owner. No HTTP restore route."""
import argparse
import base64
from datetime import datetime, timezone
from getpass import getpass
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from accounts import Accounts
from workspace import Workspace, Conflict

MAGIC = b'PASAL-BACKUP-1\n'


def cipher(passphrase, salt):
    if len(passphrase) < 16:
        raise ValueError('Use a backup passphrase with at least 16 characters.')
    key = Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(passphrase.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def export(shop, path, passphrase):
    state = shop.read()
    snapshot = dict(version=1, saved=datetime.now(timezone.utc).isoformat(),
                    revision=state['revision'], data=state['payload'])
    salt = os.urandom(16)
    content = json.dumps(snapshot,ensure_ascii=False,allow_nan=False).encode()
    token = cipher(passphrase,salt).encrypt(content)
    with open(path,'xb',opener=lambda name,flags:os.open(name,flags,0o600)) as out:
        out.write(MAGIC+salt+token)
    return snapshot


def inspect(path, passphrase):
    with path.open('rb') as source:
        if source.read(len(MAGIC)) != MAGIC:
            raise InvalidToken
        salt = source.read(16)
        if len(salt) != 16:
            raise InvalidToken
        snapshot = json.loads(cipher(passphrase,salt).decrypt(source.read()))
    if snapshot.get('version') != 1:
        raise InvalidToken
    return snapshot


def owner_workspace(service, form):
    user = service.authenticate(form)
    if user['role'] != 'owner':
        raise PermissionError
    return service.workspace(user)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['export','inspect','restore'])
    parser.add_argument('path',type=Path)
    args = parser.parse_args()
    if args.action != 'inspect':
        config = json.loads(Path(__file__).with_name('.env.pg').read_text(encoding='utf8'))
        shop = owner_workspace(Accounts(Workspace(**config)),dict(
            username=input('Local owner username: '),password=getpass('Owner password: ')))
    password = getpass('Backup passphrase: ')
    if args.action == 'export':
        if password != getpass('Repeat backup passphrase: '):
            raise SystemExit('Passphrases do not match.')
        export(shop,args.path,password)
    backup = inspect(args.path,password)
    data = backup['data']
    print('Shop',repr(data.get('shop',{}).get('name')), 'saved',backup['saved'])
    print('Products',len(data['items']),'bills',len(data['bills']),'requests',len(data['requests']))
    if args.action == 'restore':
        print('Destination',repr(shop.read()['payload']['shop']['name']))
        if input('Type RESTORE to copy this trusted snapshot into the empty shop: ') != 'RESTORE':
            raise SystemExit('Cancelled.')
        shop.restore_empty(data)
        print('Restored. Reload the destination shop.')


if __name__ == '__main__':
    try:
        main()
    except InvalidToken:
        raise SystemExit('Incorrect passphrase or damaged backup.')
    except Conflict:
        raise SystemExit('Restore requires a fresh, untouched shop. No changes made.')
    except FileExistsError:
        raise SystemExit('Backup already exists. Choose a different filename.')
    except PermissionError:
        raise SystemExit('Check owner credentials and file permissions.')
