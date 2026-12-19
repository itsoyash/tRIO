"""Exercise the hosted application configuration with a disposable shop."""
import asyncio
import os
from pathlib import Path
import secrets
import sys
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
os.environ['WEBSITE_HOSTNAME']='pilot.example.test'
os.environ['PASAL_INVITE']=secrets.token_urlsafe(24)
import pilot
from create_store import provision
from workspace import Workspace


async def check():
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Hosted'))
    headers={'Host':pilot.HOST,'Origin':pilot.pico.ORIGIN}
    async with TestClient(TestServer(pilot.application(shop))) as client:
        assert (await client.get('/',headers=headers)).status == 200
        form = dict(username='owner',display_name='Owner',shop='Hosted store',
                    password=secrets.token_urlsafe(), mode='register')
        assert (await client.post('/api/auth',json=form,headers=headers)).status == 403
        form['code']=os.environ['PASAL_INVITE']
        response=await client.post('/api/auth',json=form,headers=headers)
        assert response.status==200
        cookie=response.cookies[pilot.COOKIE]
        assert cookie['secure'] and cookie['httponly']
        print('Hosted registration, invitation and HTTPS cookie checks passed')


asyncio.run(check())
