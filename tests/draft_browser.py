"""No model calls. Exercise a test server on a separate loopback port."""
import asyncio
import os
from pathlib import Path
import sys
from aiohttp import web

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'outputs'))
from create_store import provision
from workspace import Workspace
import pilot


async def check():
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Draft test'))
    pilot.pico.ORIGIN = 'http://127.0.0.1:8767'
    app = pilot.application(shop)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner,'127.0.0.1',8767).start()
        child = await asyncio.create_subprocess_exec('node',str(ROOT/'tests/draft.cjs'),
            env={k:v for k,v in os.environ.items() if not k.startswith('PASAL_')} | {'CODE':app['code']})
        assert await child.wait() == 0
        item, = shop.lookup('Sample Tea')
        assert item['price_paisa']==14000 and item['stock']==4
        assert len(shop.read()['payload']['items'])==1
        print('Draft persisted exactly once in PostgreSQL')
    finally:
        await runner.cleanup()


asyncio.run(check())
