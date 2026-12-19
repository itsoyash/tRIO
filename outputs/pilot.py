"""Shop registration, staff sessions and PostgreSQL API."""
import asyncio
import re
import aiohttp
import json
import os
import secrets
import time
import webbrowser
from collections import deque

from aiohttp import web
import psycopg
from dotenv import dotenv_values
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_oauth2_token

import pico
from accounts import Accounts
from workspace import Workspace, Conflict

pico.PORT = 8766
HOST = os.getenv("WEBSITE_HOSTNAME")
pico.ORIGIN = "https://" + HOST if HOST else f"http://127.0.0.1:{pico.PORT}"
HEADERS = {'Cache-Control':'no-store','X-Frame-Options':'DENY','Referrer-Policy':'strict-origin-when-cross-origin'}
COOKIE = 'pasal_session'


def reply(data):
    return web.json_response(data, headers=HEADERS)


async def account_page(req):
    return web.FileResponse(pico.ROOT/'account.html', headers=HEADERS)


@web.middleware
async def access(req, handler):
    if req.method not in ('GET','HEAD'):
        if req.headers.get('Origin') != pico.ORIGIN or req.content_type != 'application/json':
            raise web.HTTPForbidden()
    try:
        if req.path in ('/api/auth','/api/google/config'):
            return await handler(req)
        token = req.cookies.get(COOKIE)
        sessions = req.app['sessions']
        entry = sessions.get(token)
        user = None
        if entry and entry['expires'] > time.monotonic():
            user = await asyncio.to_thread(req.app['accounts'].get, entry['id'])
        if not user or user['credential_version'] != entry['version']:
            sessions.pop(token,None)
            if req.path in ('/','/account'):
                return await account_page(req)
            raise web.HTTPUnauthorized()
        if req.path not in ('/','/account','/api/session'):
            context = req.query.get('context') if req.path == '/api/live' else req.headers.get('X-Shop-Session')
            if context != entry['context']:
                raise web.HTTPUnauthorized()
        if user['role'] != 'owner' and req.path not in (
                '/', '/account','/api/session','/api/logout','/api/google/link','/api/recovery','/api/workspace','/api/register'):
            raise web.HTTPForbidden()
        req['user'] = user
        req['context'] = entry['context']
        req['workspace'] = req.app['accounts'].workspace(user)
        return await handler(req)
    except Conflict:
        raise web.HTTPConflict()
    except psycopg.errors.UniqueViolation:
        raise web.HTTPConflict()
    except (ValueError,TypeError,KeyError,ArithmeticError,psycopg.IntegrityError):
        raise web.HTTPUnprocessableEntity()
    except PermissionError:
        raise web.HTTPForbidden()
    except psycopg.Error:
        raise web.HTTPServiceUnavailable()


async def exchange_google(project, key, code, verifier):
    if not isinstance(code,str) or not 1 <= len(code) <= 512 or not isinstance(verifier,str) or not re.fullmatch(r'[A-Za-z0-9._~-]{43,128}',verifier):
        raise PermissionError
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as client:
        async with client.post(project+'/auth/v1/token?grant_type=pkce',
                headers={'apikey':key},json={'auth_code':code,'code_verifier':verifier},
                allow_redirects=False) as response:
            if response.status != 200:
                raise PermissionError
            return (await response.json())['user']


def google_identity(user):
    # Only accept verified Google identities from a Google-only Supabase account.
    if user.get('app_metadata',{}).get('providers') == ['google']:
        for identity in user.get('identities',[]):
            data = identity.get('identity_data') or {}
            sub = data.get('sub')
            if identity.get('provider') == 'google' and data.get('email_verified') is True and isinstance(sub,str) and sub:
                return sub
    raise PermissionError


async def google_config(req):
    if req.app['supabase']:
        return reply({'supabase':req.app['supabase'][0]})
    client = req.app['google_client']
    if not client:
        return reply({'client':None,'sharing':req.app['sharing']})
    nonce = secrets.token_urlsafe(32)
    result = reply({'client':client,'nonce':nonce})
    result.set_cookie('pasal_nonce',nonce,httponly=True,secure=bool(HOST),
                      samesite='Strict',max_age=600)
    return result


async def google_subject(req, form):
    if req.app['supabase']:
        grant = form.get('credential')
        if not isinstance(grant,dict):
            raise PermissionError
        try:
            user = await exchange_google(*req.app['supabase'],grant.get('code'),grant.get('verifier'))
            return google_identity(user)
        except (aiohttp.ClientError,TimeoutError,KeyError,ValueError,TypeError,AttributeError):
            raise PermissionError from None
    client = req.app['google_client']
    nonce = req.cookies.get('pasal_nonce')
    token = form.get('credential')
    if not client or not nonce or not isinstance(token,str) or not 1 <= len(token) <= 8192:
        raise PermissionError
    try:
        claims = await asyncio.wait_for(asyncio.to_thread(
            verify_oauth2_token, token, Request(), client),timeout=10)
    except (GoogleAuthError,ValueError,TimeoutError):
        raise PermissionError from None
    sub = claims.get('sub')
    if not isinstance(sub,str) or not sub or claims.get('nonce') != nonce:
        raise PermissionError
    return sub


async def link_google(req):
    form = await req.json()
    async with req.app['hash_slots']:
        subject = None if form.get('unlink') is True else await google_subject(req,form)
        await asyncio.to_thread(req.app['accounts'].set_google,req['user'],form['password'],subject)
    return await logout(req)


async def auth(req):
    form = await req.json()
    mode = form['mode']
    accounts = req.app['accounts']
    now = time.monotonic()
    attempts = req.app['attempts']
    while attempts and attempts[0] < now-60:
        attempts.popleft()
    if len(attempts) >= 20:
        raise web.HTTPTooManyRequests()
    attempts.append(now)
    async with req.app['hash_slots']:
        if mode == 'login':
            user = await asyncio.to_thread(accounts.authenticate,form)
        elif mode == 'google':
            subject = await google_subject(req,form)
            user = await asyncio.to_thread(accounts.google_login,subject)
        elif mode == 'recover':
            user = await asyncio.to_thread(accounts.recover,form)
        elif mode in ('claim','register'):
            if req.app['sharing'] or (HOST and mode == 'claim'):
                raise web.HTTPForbidden()
            if (mode == 'claim' or HOST) and not secrets.compare_digest(
                    str(form.get('code','')).encode(),req.app['code'].encode()):
                raise web.HTTPForbidden()
            user = await asyncio.to_thread(accounts.create,form,claim=mode=='claim')
        else:
            raise ValueError
    sessions = req.app['sessions']
    for key in list(sessions):
        if sessions[key]['expires'] <= now or key == req.cookies.get(COOKIE):
            sessions.pop(key,None)
    token = secrets.token_urlsafe(32)
    sessions[token] = dict(id=user['id'],version=user['credential_version'],context=secrets.token_hex(16),expires=now+8*3600)
    result = reply({'ok':True})
    result.del_cookie('pasal_nonce')
    result.set_cookie(COOKIE,token,httponly=True,secure=bool(HOST),samesite='Strict',max_age=8*3600)
    return result


async def issue_recovery(req):
    body = await req.json()
    async with req.app['hash_slots']:
        code = await asyncio.to_thread(req.app['accounts'].issue_recovery,
                                       req['user'],body['password'])
    return reply({'code':code})


async def session(req):
    return reply(dict(req['user'],context=req['context']))


async def logout(req):
    req.app['sessions'].pop(req.cookies.get(COOKIE),None)
    result = reply({'ok':True})
    result.del_cookie('pasal_nonce')
    result.del_cookie(COOKIE)
    return result


async def team(req):
    service, owner = req.app['accounts'],req['user']
    disable = None
    if req.method == 'POST':
        form = await req.json()
        if 'disable' in form:
            disable = form['disable']
        else:
            async with req.app['hash_slots']:
                await asyncio.to_thread(service.create,form,owner=owner)
    return reply(await asyncio.to_thread(service.staff,owner,disable))


def cashier_view(result):
    data = result['payload']
    index = result.get('index')
    # Return only the receipt just issued, with its original sequence number.
    bills = [] if index is None else [dict(data['bills'][index],number=len(data['bills'])-index)]
    shop = {k:v for k,v in data.get('shop',{}).items()
            if k in ('name','address','phone','prefix','logo','qr','note')}
    items = [{k:v for k,v in x.items() if k in (
        'id','name','np','roman','sku','unit','stock','shelf','price','category','emoji','photo','bestBefore'
    )} for x in data['items'] if not x.get('archived')]
    return dict(revision=result['revision'], index=0,
                payload=dict(shop=shop,items=items,bills=bills,recent=[],requests=[],
                             nextBill=len(data['bills'])+1))


async def workspace(req):
    shop, user = req['workspace'],req['user']
    cashier = user['role']=='cashier'
    if req.method == 'GET':
        known = int(req.query.get('since','-1'))
        result = await asyncio.to_thread(shop.read,known)
        if result['revision'] == known:
            return web.Response(status=204,headers=HEADERS)
    elif req.method == 'POST':
        body = await req.json()
        if cashier and body['action'] != 'sale':
            raise web.HTTPForbidden()
        body['cashier'] = user['display_name']
        body['operator'] = user['id']
        result = await asyncio.to_thread(shop.register,body)
    else:
        if cashier:
            raise web.HTTPForbidden()
        body = await req.json()
        result = await asyncio.to_thread(shop.write, body['revision'], body['payload'])
    return reply(cashier_view(result) if cashier else result)


def application(shop, *, sharing=False):
    a = web.Application(middlewares=[pico.local,access], client_max_size=16*1024**2)
    a['accounts'] = Accounts(shop)
    a['google_client'] = (os.getenv('GOOGLE_CLIENT_ID') or
        dotenv_values(pico.ROOT/'.env',encoding='utf-8-sig',interpolate=False).get('GOOGLE_CLIENT_ID'))
    a['sessions'] = {}
    a['attempts'] = deque()
    a['hash_slots'] = asyncio.Semaphore(2)
    a['sharing'] = sharing
    project = os.getenv('SUPABASE_URL','').rstrip('/')
    key = os.getenv('SUPABASE_PUBLISHABLE_KEY')
    a['supabase'] = None
    if project and key and not sharing:
        if not re.fullmatch(r'https://[a-z0-9-]+[.]supabase[.]co',project):
            raise ValueError('Expected a hosted Supabase project URL')
        a['supabase'] = (project,key)
    if sharing:
        a['google_client'] = None
    a['code'] = os.environ['PASAL_INVITE'] if HOST and not sharing else secrets.token_hex(8)
    if HOST and len(a['code']) < 16:
        raise ValueError('Missing shop registration invitation')
    a['busy'] = asyncio.Lock()
    a.add_routes([web.get('/',pico.home),web.get('/account',account_page),
                  web.get('/api/google/config',google_config),web.post('/api/google/link',link_google),
                  web.post('/api/recovery',issue_recovery),web.post('/api/auth',auth),web.get('/api/session',session),
                  web.post('/api/logout',logout),web.get('/api/team',team),web.post('/api/team',team),
                  web.post('/api/register',workspace),web.get('/api/workspace',workspace),
                  web.put('/api/workspace',workspace),web.get('/api/live',pico.live),
                  web.get('/api/status',pico.status)])
    return a


async def main():
    config = os.environ['PASAL_WORKSPACE'] if HOST else (pico.ROOT/'.env.pg').read_text(encoding='utf8')
    shop = Workspace(**json.loads(config))
    await asyncio.to_thread(shop.read)
    app = application(shop)
    runner = web.AppRunner(app,access_log=None)
    await runner.setup()
    if HOST:
        await web.TCPSite(runner,os.getenv('PASAL_BIND','0.0.0.0'),int(os.getenv('PORT','8000'))).start()
    else:
        await web.TCPSite(runner,'127.0.0.1',pico.PORT).start()
        print('PostgreSQL pilot',pico.ORIGIN,'  Existing shop setup code:',app['code'],flush=True)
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
