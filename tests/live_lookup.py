"""Simulated Gemini Live requests against a real, disposable PostgreSQL store."""
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
import os
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
import pico
import pico_tools
from contextlib import redirect_stdout
from io import StringIO
from pico import types
from workspace import Workspace
from create_store import provision


async def test():
    attempts = []
    @asynccontextmanager
    async def connect(model, config):
        attempts.append(model)
        if model == pico.LIVE_MODEL:
            raise ValueError(config)
        yield model
    client = SimpleNamespace(live=SimpleNamespace(connect=connect))
    async with AsyncExitStack() as stack:
        assert await pico.connect_live(stack,client,pico.LIVE_MODEL,'model unavailable') == pico.PREVIOUS_MODEL
        try:
            await pico.connect_live(stack,client,pico.LIVE_MODEL,'model quota exhausted')
        except ValueError:
            pass
        assert attempts == [pico.LIVE_MODEL,pico.PREVIOUS_MODEL,pico.LIVE_MODEL]
    shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Live test'))
    rice = dict(id=2, name='Rice', np='चामल', price=90, stock=3, unit='kg', photo='private')
    data = dict(items=[rice], bills=[], requests=[], recent=[], profile={'name':'private'})
    shop.write(0,data)
    assert not pico.config('Zephyr',{}).tools
    cfg = pico.config('Zephyr',{'catalog':['private']},shop.lookup)
    assert cfg.tools and 'private' not in str(cfg)
    from uuid import uuid4
    owner=uuid4()
    def memory(change=None):
        return shop.notes(owner,change)
    note=dict(subject="Delivery",information="Tuesdays only")
    class Notes:
        async def receive(self):
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                function_calls=[types.FunctionCall(id='n',name='save_note',args=note)]))
            sink.closed=True
        async def send_tool_response(self,function_responses):
            assert function_responses[0].response['saved']
        async def send_json(self,payload):
            assert payload['savedNote']=='Delivery'
    sink=Notes()
    sink.closed=False
    await pico.replies(sink,sink,memory=memory)
    assert shop.notes(uuid4())==[]
    reconnect=pico.config('Zephyr',{},shop.lookup,True,shop.report,memory())
    assert note['information'] in reconnect.system_instruction
    assert note['information'] not in pico.config('Zephyr',{},shop.lookup,True,shop.report).system_instruction
    socket = SimpleNamespace(closed=False)
    assert len(pico_tools._NE_SMALL)==100
    assert pico_tools.nepali_number(101140)=='एक लाख एक हजार एक सय चालीस'
    item=dict(name='Tea 24',nepali='चिया 24',price_paisa=14050,unit='packet',stock=12)
    assert pico_tools.shop_answer(item,'price',spoken=True)=='चिया 24, एक सय चालीस रुपैयाँ पचास पैसा पर्छ।'
    assert pico_tools.shop_answer(item,'price',True)=='Tea 24, 140.5 rupees.'
    assert pico_tools.shop_answer(item,'stock',spoken=True)=='चिया 24 बाह्र प्याकेट बाँकी छ।'
    assert pico_tools.shop_answer(dict(item,stock=0),'stock')=='चिया 24 सकियो।'
    stocks = []
    answered = asyncio.Event()

    class Session:
        async def receive(self):
            for i in range(2):
                if i:
                    await asyncio.wait_for(answered.wait(), 5)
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
            answered.set()

    await pico.replies(Session(),socket,shop.lookup)
    assert stocks == [3,2]
    reads = []
    def lookup(term):
        reads.append(term)
        return shop.lookup(term)
    run = pico_tools.handlers(socket,lookup,False,None,True,None,{},None,{"store":"test"})
    calls = [types.FunctionCall(id=str(i),name="lookup_product",args={"term":"Rice"}) for i in range(2)]
    log = StringIO()
    with redirect_stdout(log):
        pair = await run(calls)
        assert [r.id for r in pair] == ["0","1"] and reads == ["Rice"]
        assert pair[0].response["matches"][0]["price_paisa"] == 9000
        rice["price"] = 91
        shop.write(2,data)
        assert (await run(calls))[0].response["matches"][0]["price_paisa"] == 9100
        for name in ("save_note","propose_product","shop_report","private_term"):
            denied, = await run([types.FunctionCall(id="deny",name=name,args={"term":"Rice"})])
            assert "error" in denied.response
    assert "Rice" not in log.getvalue() and "private_term" not in log.getvalue()
    assert log.getvalue().count("denied") == 4
    from threading import Barrier
    both = Barrier(2,timeout=3)
    def concurrent_lookup(term):
        both.wait()
        return []
    def concurrent_report(*args):
        both.wait()
        return {"days":1}
    parallel = pico_tools.handlers(socket,concurrent_lookup,False,None,True,concurrent_report,{},None,None)
    summary = types.FunctionCall(id="report",name="shop_report",args={"days":1})
    answers = await parallel([calls[0],summary])
    assert answers[0].response["matches"] == [] and answers[1].response == {"days":1}
    for by_id in (True, False):
        started, stopped = asyncio.Event(), asyncio.Event()
        async def slow_camera():
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        class Interrupted:
            async def receive(self):
                yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                    function_calls=[types.FunctionCall(id='photo',name='lookup_product',
                                                      args={'term':'','camera':True})]))
                await started.wait()
                if by_id:
                    yield types.LiveServerMessage(tool_call_cancellation=types.LiveServerToolCallCancellation(ids=['photo']))
                else:
                    yield types.LiveServerMessage(server_content=types.LiveServerContent(interrupted=True))
                await stopped.wait()
                self.closed=True
            async def send_json(self, message):
                assert message == {'interrupted':True}
            async def send_tool_response(self, **kwargs):
                raise AssertionError('Sent stale photo')
        stream=Interrupted()
        stream.closed=False
        await asyncio.wait_for(pico.replies(stream,stream,shop.lookup,visual=slow_camera),2)
    report = lambda days,scope,name: shop.report(days,[2])
    cfg = pico.config('Zephyr',{},shop.lookup,True,report)
    assert 'shop_report' in [tool.name for tool in cfg.tools[0].function_declarations]
    class ReportSession:
        async def receive(self):
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                function_calls=[types.FunctionCall(id='stats',name='shop_report',args={'days':1})]))
            socket.closed=True

        async def send_tool_response(self,function_responses):
            result = function_responses[0].response
            assert result['gross_profit_npr']==0 and result['recent'][0]['stock']==2
            assert 'private' not in str(result)

    socket.closed=False
    await pico.replies(ReportSession(),socket,shop.lookup,report=report)
    assert pico.config('Zephyr',{},drafts=True).tools[0].function_declarations[0].name=='propose_product'
    combined = pico.config('Zephyr',{},shop.lookup,True)
    assert len(combined.tools[0].function_declarations)==2
    assert pico_tools.draft_fields({'price':140}) == {'price':140}
    assert pico_tools.draft_fields({'name':'चीनी','stock':-1,'price':True})=={'name':'चीनी'}
    messages = []
    turns=[]
    class DraftSession:
        async def receive(self):
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                function_calls=[types.FunctionCall(id='new',name='propose_product',
                    args={'name':'Sample Tea','price':140,'store':'ignored'})]))
            for patch in ({'stock':4},{'price':150},{'cancel':True},{'stock':2}):
                yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                    function_calls=[types.FunctionCall(id='next',name='propose_product',args=patch)]))
            socket.closed = True

        async def send_tool_response(self, function_responses):
            turns.append(function_responses[0].response)

    async def receive_json(message):
        messages.append(message)
    socket = SimpleNamespace(closed=False,send_json=receive_json)
    await pico.replies(DraftSession(),socket,drafts=True)
    assert messages[0]=={'draft':{'name':'Sample Tea','price':140}}
    assert turns[0]['next_field']=='stock'
    assert turns[1]['status']=='pending_owner_review'
    assert turns[2]['item']=={'name':'Sample Tea','price':150,'stock':4}
    assert messages[3]=={'cancelDraft':True}
    assert turns[4]['next_field']=='name' and turns[4]['item']=={'stock':2}
    assert not shop.lookup('Sample Tea')
    data['items'].append(dict(id=4,name='Chromart Glasses',price=1000,unit='piece',stock=1))
    shop.write(3,data)
    assert shop.lookup('Chrome smart glasses')[0]['price_paisa']==100000
    async def camera():
        return shop.product(4)
    fc=types.FunctionCall(id='pic',name='lookup_product',args={'term':'camera','camera':True})
    reply=await pico_tools.product_response(fc,shop.lookup,camera)
    assert reply.response['matches'][0]['price_npr']==1000
    assert reply.response['answer']=='Chromart Glasses, 1000 रुपैयाँ पर्छ।'
    fc.args={'term':'Uno','camera':True}
    maybe = lambda term: [dict(shop.product(4)[0],name='Uno',possible_match=True)]
    guess = await pico_tools.product_response(fc,maybe)
    assert 'Uno हो?' in guess.response['answer'] and '1000 रुपैयाँ' in guess.response['answer']
    missing = await pico_tools.product_response(fc,lambda term: [])
    assert 'घुमाएर' in missing.response['answer']
    fc.args={'term':'unrecognized','intent':'price'}
    assert (await pico_tools.product_response(fc,shop.lookup,camera)).response['answer']==reply.response['answer']
    fc.args={'term':'Rice','intent':'stock'}
    assert '2 किलो' in (await pico_tools.product_response(fc,shop.lookup)).response['answer']
    assert 'A3' in pico_tools.shop_answer(dict(rice,shelf='A3'),'location')
    class Read:
        async def send_realtime_input(self, **kw):
            spoken.append(kw['text'])
    class Commands:
        async def __aiter__(self):
            yield SimpleNamespace(type=pico.WSMsgType.TEXT,data='{"readPrice":4,"price":1}')

        async def send_json(self,message):
            assert message['matched'] and '1000 रुपैयाँ' in message['shopAnswer']

    spoken=[]
    await pico.relay(Read(),Commands(),product=shop.product)
    assert len(spoken)==1 and 'एक हजार रुपैयाँ' in spoken[0]
    await pico.relay(Read(),Commands())
    assert len(spoken)==1
    async def unreadable():
        yield SimpleNamespace(type=pico.WSMsgType.TEXT,data='{"readLabel":true}')
    await pico.relay(Read(),unreadable())
    assert len(spoken)==1
    await pico.relay(Read(),unreadable(),product=shop.product)
    assert len(spoken)==2 and 'lookup_product' in spoken[-1]
    class Candidate:
        async def __aiter__(self):
            yield SimpleNamespace(type=pico.WSMsgType.TEXT,data='{"readPrice":4,"possible":true,"price":1}')

        async def send_json(self,message):
            assert not message['matched'] and 'हो?' in message['shopAnswer']
            assert '1000 रुपैयाँ' in message['shopAnswer']

    await pico.relay(Read(),Candidate(),product=shop.product)
    assert 'हो?' in spoken[-1]
    # Reuse only complete matching speech after a fresh price check.
    sent=[]
    class Replay(Commands):
        async def send_json(self,message):
            sent.append(message)
        async def send_bytes(self,chunk):
            sent.append(chunk)
    prices=pico.PriceAudio()
    await pico.relay(Read(),Replay(),product=shop.product,prices=prices)
    prices.text="wrong price"
    prices.audio.extend(b"bad")
    prices.finish()
    assert not prices.saved
    await pico.relay(Read(),Replay(),product=shop.product,prices=prices)
    prices.text=prices.line
    prices.audio.extend(b"ab"*3200)
    prices.finish()
    await pico.relay(Read(),Replay(),product=shop.product,prices=prices)
    assert sent[-3:]==[b"ab"*2400,b"ab"*800,{"complete":True}]
    await pico.relay(Read(),Replay(),product=lambda i:[dict(shop.product(i)[0],price_paisa=30100)],prices=prices)
    assert '301 रुपैयाँ' in sent[-1]['shopAnswer'] and 'तीन सय एक' in spoken[-1]
    data['items'][1].update(stock=0,stockPending=True)
    shop.write(4,data)
    assert shop.lookup('glasses')[0]['stockPending']
    assert 'unspecified' in pico_tools.shop_answer(shop.product(4)[0],'stock',True)
    data['items'][1].update(stock=3)
    shop.write(5,data)
    assert not shop.product(4)[0].get('stockPending')
    print('Pico proposal produced a review card without writing inventory')
    print('Live lookup refreshed across turns without sharing private fields')


asyncio.run(test())
