"""One temporary Quick Tunnel to the shop, with an isolated HTTPS session store."""
import asyncio
import json
import os
from pathlib import Path
import re
import shutil
import socket

from aiohttp import web
import pilot
from workspace import Workspace

ROOT = Path(__file__).resolve().parent
STATE = Path.home()/'.pasal-sathi'/'sharing'
URL = STATE/'url.txt'
STOP = STATE/'stop'
QR = STATE/'phone.png'


def app_for_host(shop, hostname):
    if not re.fullmatch(r'[a-z0-9-]+\.trycloudflare\.com',hostname):
        raise ValueError('Unexpected tunnel hostname')
    pilot.HOST = hostname
    pilot.pico.ORIGIN = 'https://' + hostname
    app = pilot.application(shop, sharing=True)
    return app


async def start():
    exe = shutil.which('cloudflared') or ROOT.parent/'work'/'cloudflared.exe'
    if not Path(exe).is_file():
        raise SystemExit('Install cloudflared on PATH first.')
    config = json.loads((ROOT/'.env.pg').read_text(encoding='utf8'))
    shop = Workspace(**config)
    await asyncio.to_thread(shop.read)
    STATE.mkdir(mode=0o700, parents=True,exist_ok=True)
    if URL.exists():
        raise SystemExit('Sharing already started. Check '+str(URL))
    STOP.unlink(missing_ok=True)
    sock = socket.socket()
    sock.bind(('127.0.0.1',0))
    origin = 'http://127.0.0.1:'+str(sock.getsockname()[1])
    proc = await asyncio.create_subprocess_exec(
        str(exe),'tunnel','--no-autoupdate','--protocol','http2','--url',origin,
        stderr=asyncio.subprocess.STDOUT,stdout=asyncio.subprocess.PIPE)
    runner = None
    try:
        while proc.returncode is None:
            if STOP.exists():
                break
            try:
                raw = await asyncio.wait_for(proc.stdout.readline(),1)
            except asyncio.TimeoutError:
                continue
            if not raw:
                break
            line = raw.decode(errors='replace')
            match = re.search(r'https://([a-z0-9-]+\.trycloudflare\.com)\b',line)
            if not runner and match:
                runner = web.AppRunner(app_for_host(shop,match[1]),access_log=None)
                await runner.setup()
                await web.SockSite(runner,sock).start()
                URL.write_text(match[0],encoding='utf8')
                print('Shop link',match[0],flush=True)
                try:
                    import qrcode
                    import qrcode.image.pure
                    qrcode.make(match[0],image_factory=qrcode.image.pure.PyPNGImage,
                                box_size=7,border=4).save(str(QR))
                    print('Scan',QR,flush=True)
                except ImportError:
                    pass
            if 'ERR ' in line or 'Registered tunnel connection' in line:
                print(line.strip()[:350],flush=True)
    finally:
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()
        URL.unlink(missing_ok=True)
        QR.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        if runner:
            await runner.cleanup()
        sock.close()
    if proc.returncode and not runner:
        raise SystemExit('Could not establish the tunnel.')


if __name__=='__main__':
    try:
        asyncio.run(start())
    except KeyboardInterrupt:
        pass
