"""No model calls unless RACK_DEMO points to a test photo. Exercise a test server on a separate loopback port."""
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
    if os.getenv('RACK_STUB'):
        async def fake_scan(key, image, catalog):
            assert catalog[0]['name']=='Pin holder'
            return [{'id':catalog[0]['id'],'box_2d':[491,769,634,965]}]
        pilot.detect_rack=fake_scan
        os.environ['GEMINI_API_KEY']='unit-test'
    app = pilot.application(shop)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner,'127.0.0.1',8767).start()
        child = await asyncio.create_subprocess_exec('node',str(ROOT/'tests/draft.cjs'),
            env={k:v for k,v in os.environ.items() if not k.startswith('PASAL_')} | {'CODE':app['code']})
        assert await child.wait() == 0
        item, = shop.lookup('Pin holder' if os.getenv('RACK_DEMO') else 'Sample Tea')
        if os.getenv('RACK_DEMO'):
            assert item['shelf'].startswith('Rack B')
        assert item['price_paisa']==14000 and item['stock']==4
        assert len(shop.read()['payload']['items'])==1
        print('Draft persisted exactly once in PostgreSQL')
    finally:
        await runner.cleanup()


asyncio.run(check())
