"""Check account binding and sessions without contacting a Google account."""
import asyncio
import os
from pathlib import Path
import sys
import secrets
from unittest.mock import patch
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
from create_store import provision
from workspace import Workspace
import pilot


async def check():
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Sign-in test'))
    headers = {'Host':pilot.pico.ORIGIN.split('//')[1],'Origin':pilot.pico.ORIGIN}
    with patch.dict(os.environ, GOOGLE_CLIENT_ID='example.apps.googleusercontent.com'):
        app = pilot.application(shop)
    async with TestClient(TestServer(app),headers=headers) as client:
        password = secrets.token_urlsafe(24)
        form = dict(username='owner',display_name='Owner',shop='Test',password=password,mode='register')
        assert (await client.post('/api/auth',json=form)).status == 200
        session = await (await client.get('/api/session')).json()
        context = {'X-Shop-Session':session['context']}
        config = await (await client.get('/api/google/config')).json()
        grant = dict(mode='google', credential='mocked-response')
        claims = dict(sub='unique-subject', nonce='wrong')
        with patch.object(pilot,'verify_oauth2_token',return_value=claims) as verify:
            assert (await client.post('/api/auth',json=grant)).status==403
            assert verify.call_args.args[2]==config['client']
            claims['nonce']=config['nonce']
            assert (await client.post('/api/auth',json=grant)).status==403
            assert (await client.post('/api/google/link',headers=context,
                    json=dict(grant,password='incorrect password'))).status==403
            assert (await client.post('/api/google/link',headers=context,
                    json=dict(grant,password=password))).status==200
            assert (await client.get('/api/session')).status==401
            claims['nonce']=(await (await client.get('/api/google/config')).json())['nonce']
            assert (await client.post('/api/auth',json=grant)).status==200
            linked = await (await client.get('/api/session')).json()
            assert linked['google_linked'] and linked['id']==session['id']
            assert (await client.post('/api/google/link',headers={'X-Shop-Session':linked['context']},
                    json=dict(unlink=True,password=password))).status==200
            claims['nonce']=(await (await client.get('/api/google/config')).json())['nonce']
            assert (await client.post('/api/auth',json=grant)).status==403
    print('Google account binding, session renewal and unlink checks passed with mocked verification')


asyncio.run(check())
