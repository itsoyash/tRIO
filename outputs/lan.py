"""Serve the local shop over HTTPS on one private IPv4 interface."""
import argparse
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Interface, IPv4Network, ip_address
import json
import os
from pathlib import Path
import ssl

from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
import pilot


def private_interface(value):
    interface = IPv4Interface(value)
    if '/' not in value or not any(interface.network.subnet_of(IPv4Network(block))
                                   for block in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise argparse.ArgumentTypeError('Choose a private IPv4 address with its subnet prefix.')
    return interface


def certificate(address, directory):
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    keyfile = directory/'host.pem'
    public = directory/f'Dokane-{address}.cer'
    now = datetime.now(timezone.utc)
    if not keyfile.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        with os.fdopen(os.open(keyfile,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
            f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    cert = x509.load_pem_x509_certificate(public.read_bytes()) if public.exists() else None
    if not cert or cert.not_valid_after_utc <= now+timedelta(days=1):
        key = serialization.load_pem_private_key(keyfile.read_bytes(), password=None)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, str(address))])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=90))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]),critical=False)
                .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
                .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
                .sign(key,hashes.SHA256()))
        public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(public,keyfile)
    print('Public certificate:',public,'\nSHA256:',cert.fingerprint(hashes.SHA256()).hex(),flush=True)
    return ctx


def lan_app(shop, interface):
    pilot.HOST = f'{interface.ip}:8443'
    pilot.pico.ORIGIN = 'https://' + pilot.HOST
    app = pilot.application(shop, sharing=True)
    app['local_only'] = True

    @web.middleware
    async def restrict(req, handler):
        if not req.remote or ip_address(req.remote) not in interface.network:
            raise web.HTTPForbidden()
        if req.path in ('/api/live','/api/racks/scan'):
            raise web.HTTPForbidden()
        if req.path == '/api/status':
            return web.json_response(dict(app='Pico',configured=False,local=True))
        return await handler(req)

    app.middlewares.insert(0,restrict)
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('interface',type=private_interface)
    interface = parser.parse_args().interface
    shop = pilot.Workspace(**json.loads((pilot.pico.ROOT/'.env.pg').read_text(encoding='utf8')))
    shop.read()
    ctx = certificate(interface.ip,Path.home()/'.dokane'/'lan')
    web.run_app(lan_app(shop,interface),host=str(interface.ip),port=8443,ssl_context=ctx,access_log=None)
