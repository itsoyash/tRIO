"""Local tests for the temporary phone link. No Cloudflare connection needed."""
import asyncio
import os
from pathlib import Path
import secrets
import sys
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
from create_store import provision
from share_shop import app_for_host
from workspace import Workspace


async def check():
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Phone test'))
    host = 'shop-test.trycloudflare.com'
    app = app_for_host(shop,host)
    form = dict(username='user',password=secrets.token_urlsafe(),display_name='Test',shop='Phone')
    app['accounts'].create(form)
    async with TestClient(TestServer(app),headers={'Host':host,'Origin':'https://'+host}) as client:
        assert (await client.get('/')).status == 200
        assert (await client.get('/api/workspace')).status == 401
        assert (await client.get('/api/google/config')).status == 200
        for mode in ('claim','register'):
            assert (await client.post('/api/auth',json=dict(form,mode=mode))).status == 403
        result = await client.post('/api/auth',json=dict(form,mode='login'))
        assert result.status == 200 and result.cookies['pasal_session']['secure']
        print('Phone sharing accepts shop logins and blocks registration and unauthenticated data access')


asyncio.run(check())
