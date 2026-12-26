"""Local-only checks, without shop data or a provider connection."""
import argparse
import asyncio
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

from aiohttp import web
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'outputs'))
import lan


async def check():
    try:
        lan.private_interface('192.168.1.1/0')
    except argparse.ArgumentTypeError:
        pass
    else:
        raise AssertionError('Overbroad subnet allowed')
    interface = lan.private_interface('192.168.1.20/24')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        lan.certificate(interface.ip,path)
        original = (path/'host.pem').read_bytes()
        lan.certificate(interface.ip,path)
        assert (path/'host.pem').read_bytes() == original
    shop = SimpleNamespace(dsn='',store=None,principal=None)
    app = lan.lan_app(shop,interface)
    assert app['sharing'] and app['local_only'] and not app['google_client']
    async def ok(req):
        return web.Response()
    for peer,path,expected in [('192.168.1.45','/',200),('192.168.2.45','/',403),
                               ('192.168.1.45','/api/live',403),('192.168.1.45','/api/racks/scan',403)]:
        try:
            response = await app.middlewares[0](SimpleNamespace(remote=peer,path=path),ok)
        except web.HTTPForbidden as exc:
            response = exc
        assert response.status == expected


if __name__ == '__main__':
    asyncio.run(check())
