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
            with patch.dict(os.environ,SUPABASE_URL='https://test.supabase.co',SUPABASE_PUBLISHABLE_KEY='test-key'):
                oauth_app=pilot.application(shop)
            async with TestClient(TestServer(oauth_app),headers=headers) as oauth_client:
                assert (await (await oauth_client.get('/api/google/config')).json())=={'supabase':oauth_app['supabase'][0]}
                identity=dict(provider='google',identity_data=dict(sub=claims['sub'],email_verified=False))
                profile=dict(app_metadata=dict(providers=['google']),identities=[identity])
                oauth=dict(mode='google',credential=dict(code='sample',verifier='a'*64))
                with patch.object(pilot,'exchange_google',return_value=profile):
                    assert (await oauth_client.post('/api/auth',json=oauth)).status==403
                    identity['identity_data']['email_verified']=True
                    assert (await oauth_client.post('/api/auth',json=oauth)).status==200
                    oauth_user=await (await oauth_client.get('/api/session')).json()
                    assert oauth_user['id']==session['id']
                    identity['identity_data']['sub']='first-time-owner'
                    response=await oauth_client.post('/api/auth',json=oauth)
                    ticket=(await response.json())['onboarding']
                    signup=dict(mode='google_owner',shop='New shop',display_name='New owner',
                                ticket='invalid',role='cashier',store_id=session['store_id'])
                    assert (await oauth_client.post('/api/auth',json=signup)).status==403
                    signup['ticket']=ticket
                    assert (await oauth_client.post('/api/auth',json=signup)).status==200
                    owner=await (await oauth_client.get('/api/session')).json()
                    assert owner['google_only'] and owner['role']=='owner'
                    assert owner['store_id']!=session['store_id']
                    state=await (await oauth_client.get('/api/workspace',
                        headers={'X-Shop-Session':owner['context']})).json()
                    assert state['payload']['items']==[] and state['payload']['shop']['name']=='New shop'
                    assert (await oauth_client.post('/api/auth',json=signup)).status==403
                    assert (await oauth_client.post('/api/auth',json=dict(
                        mode='login',username=owner['username'],password=password))).status==403
                    assert (await oauth_client.post('/api/auth',json=oauth)).status==200
                    returning=await (await oauth_client.get('/api/session')).json()
                    assert returning['id']==owner['id'] and returning['store_id']==owner['store_id']
                    with shop.connection() as conn:
                        conn.execute("UPDATE shop_accounts SET enabled=false WHERE id=%s",(owner['id'],))
                    assert (await oauth_client.post('/api/auth',json=oauth)).status==403
            assert (await client.post('/api/google/link',headers={'X-Shop-Session':linked['context']},
                    json=dict(unlink=True,password=password))).status==200
            claims['nonce']=(await (await client.get('/api/google/config')).json())['nonce']
            assert (await client.post('/api/auth',json=grant)).status==403
    print('Google account binding, session renewal and unlink checks passed with mocked verification')


asyncio.run(check())
