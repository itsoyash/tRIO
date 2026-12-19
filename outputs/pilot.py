"""Local PostgreSQL pilot. Keep the existing browser-only app independent."""
import asyncio
import json
import secrets
import webbrowser

from aiohttp import web
import psycopg

import pico
from workspace import Workspace, Conflict

pico.PORT = 8766
pico.ORIGIN = f"http://127.0.0.1:{pico.PORT}"


@web.middleware
async def owner(req, handler):
    if not secrets.compare_digest(req.cookies.get('pasal_owner', '').encode(),
                                  req.app['session'].encode()):
        if req.path != '/':
            raise web.HTTPUnauthorized()
        if req.method == 'POST':
            code = (await req.post()).get('code','')
            if secrets.compare_digest(str(code).encode(), req.app['code'].encode()):
                response = web.HTTPSeeOther('/')
                response.set_cookie('pasal_owner', req.app['session'], httponly=True,
                                    samesite='Strict')
                raise response
        return web.Response(content_type='text/html', headers={'Cache-Control':'no-store'},
            text="""<!doctype html><meta charset=utf-8><title>Pasal Sathi</title>
            <form method=post><h2>Pasal Sathi · PostgreSQL</h2>
            <label>Enter the code in the pilot terminal
            <input name=code type=password required autofocus></label>
            <button>Open shop</button></form>""")
    return await handler(req)


async def workspace(req):
    shop = req.app['workspace']
    headers = {'Cache-Control':'no-store'}
    try:
        if req.method == 'GET':
            result = await asyncio.to_thread(shop.read)
        else:
            if req.headers.get('Origin') != pico.ORIGIN or req.content_type != 'application/json':
                raise web.HTTPForbidden()
            body = await req.json()
            if req.method == 'POST':
                result = await asyncio.to_thread(shop.register, body)
            else:
                result = await asyncio.to_thread(shop.write, body['revision'], body['payload'])
        return web.json_response(result, headers=headers)
    except Conflict:
        raise web.HTTPConflict()
    except (ValueError, TypeError, KeyError, ArithmeticError, psycopg.IntegrityError):
        raise web.HTTPUnprocessableEntity()
    except (PermissionError, psycopg.Error):
        raise web.HTTPServiceUnavailable()


def application(shop):
    a = web.Application(middlewares=[pico.local,owner], client_max_size=16*1024**2)
    a['workspace'] = shop
    a['session'] = secrets.token_urlsafe(32)
    a['code'] = secrets.token_hex(8)
    a['busy'] = asyncio.Lock()
    a.add_routes([web.get('/',pico.home),web.post('/',pico.home),
                  web.post('/api/register',workspace),web.get('/api/workspace',workspace),web.put('/api/workspace',workspace),
                  web.get('/api/live',pico.live),web.get('/api/status',pico.status)])
    return a


async def main():
    shop = Workspace(**json.loads((pico.ROOT/'.env.pg').read_text(encoding='utf8')))
    await asyncio.to_thread(shop.read)
    app = application(shop)
    runner = web.AppRunner(app,access_log=None)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',pico.PORT).start()
    print('PostgreSQL pilot',pico.ORIGIN,'  Sign-in code:',app['code'],flush=True)
    webbrowser.open(pico.ORIGIN)
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
