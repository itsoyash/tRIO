"""Exercise an isolated pilot on port 8766 using a migrated test database."""
import asyncio
import os
import sys
from pathlib import Path
from aiohttp import web

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'outputs'))
from create_store import provision
from workspace import Workspace
import pilot


async def check():
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Browser test'))
    app = pilot.application(shop)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner,'127.0.0.1',8766).start()
        child = await asyncio.create_subprocess_exec('node',str(ROOT/'tests/pilot.cjs'),
            env={k:v for k,v in os.environ.items() if not k.startswith('PASAL_')} | {'CODE':app['code']})
        assert await child.wait() == 0
        assert shop.lookup('A')[0]['stock'] == 2
        assert len(shop.read()['payload']['bills']) == 2
    finally:
        await runner.cleanup()


asyncio.run(check())
