"""Simulated Gemini Live requests against a real, disposable PostgreSQL store."""
import asyncio
import os
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
import pico
from pico import types
from workspace import Workspace
from create_store import provision


async def test():
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Live test'))
    rice = dict(id=2, name='Rice', np='चामल', price=90, stock=3, unit='kg', photo='private')
    data = dict(items=[rice], bills=[], requests=[], recent=[], profile={'name':'private'})
    shop.write(0,data)
    assert not pico.config('Zephyr',{}).tools
    cfg = pico.config('Zephyr',{'catalog':['private']},shop.lookup)
    assert cfg.tools and 'private' not in str(cfg)
    socket = SimpleNamespace(closed=False)
    stocks = []

    class Session:
        async def receive(self):
            for i in range(2):
                if i:
                    rice['stock'] -= 1
                    shop.write(1,data)
                yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                    function_calls=[types.FunctionCall(id=str(i), name='lookup_product',
                                                      args={'term':'चामल'})]))
            socket.closed=True

        async def send_tool_response(self, function_responses):
            answer, = function_responses
            assert answer.id == str(len(stocks))
            assert 'private' not in str(answer.response)
            stocks.append(answer.response['matches'][0]['stock'])

    await pico.replies(Session(),socket,shop.lookup)
    assert stocks == [3,2]
    print('Live lookup refreshed across turns without sharing private fields')


asyncio.run(test())
