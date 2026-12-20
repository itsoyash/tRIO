import asyncio
import os
from pathlib import Path
import secrets
import sys
import uuid
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
import pilot
from create_store import provision
from workspace import Workspace


async def check():
    app = pilot.application(Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Stores')))
    host = pilot.pico.ORIGIN
    headers = {'Host':host.split('//')[1],'Origin':host}
    async with TestClient(TestServer(app),headers=headers) as client:
        ctx = {}
        async def call(path,body=None,status=200):
            r = await client.request('GET' if body is None else 'POST','/api/'+path,json=body,headers=ctx)
            assert r.status==status,(path,r.status, status)
            if status==200:
                return await r.json()
        async def current():
            user=await call('session')
            ctx['X-Shop-Session']=user['context']
            return user['store_id']
        async def login(name):
            await call('auth',dict(mode='login',username=name,password=password))
            return await current()
        async def seed(n):
            data=await call('workspace')
            data['payload']['items']=[dict(id=1,name='Tea',unit='box',sku='T1',stock=n,price=12.50,unitCost=8,minimum=3)]
            data['payload']['requests']=[dict(id=1,time=9999999999999,qty=3)]
            assert (await client.put('/api/workspace',headers=ctx,json=data)).status==200

        password=secrets.token_urlsafe()
        async def register(name):
            await call('auth',dict(mode='register',shop=name,username=name,display_name=name,password=password))
            return await current()
        outsider=await register('other')
        home=await register('main')
        note=dict(subject="Supplier",information="Tea arrives on Friday")
        assert await call('notes',note)==[note]
        await seed(10)
        assert await call('notes')==[note]
        assert 'pico_notes' not in (await call('workspace'))['payload']
        await call('stores',dict(id=outsider),403)
        staff=dict(display_name='Staff',username='staff',password=password)
        await call('team',staff)
        await call('stores',dict(action='create',name='West'))
        await call('workspace',status=401)
        west=await current()
        assert west!=home
        assert await call('notes')==[]
        assert [s['id'] for s in await call('stores?names=1')]==[home,west]
        await call('profile',dict(display_name='  '),422)
        await call('profile',dict(display_name='Owner'))
        assert (await call('session'))['display_name']=='Owner'
        await seed(2)
        data=await call('stores?days=30')
        assert len(data['stores'])==2
        assert data['stores'][0]['missed']==3 and data['stores'][1]['low']==1
        move=dict(id=1,quantity=3,reason='Refill',kind='transfer',destination=home,revision=data['revision'])
        await call('move',move,409)
        assert (await call('workspace'))['payload']['items'][0]['stock']==2
        await call('move',dict(move,destination=outsider),403)
        move['quantity']=1
        await call('move',move)
        await call('move',move,409)
        assert (await call('workspace'))['payload']['items'][0]['stock']==1
        await call('stores',dict(id=home))
        await current()
        assert (await call('workspace'))['payload']['items'][0]['stock']==11
        await call('register',dict(action='sale',revision=3,lines=[dict(id=1,name='Tea',unit='box',qty=2,price=12.5)],
            requestId=str(uuid.uuid4()),discountPercent=10,method='Cash',received=''))
        workspace=app['accounts'].workspace({'store_id':home})
        figures=workspace.report(1,[1])
        assert figures['gross_profit_npr']==6.5 and figures['sales_npr']==22.5
        assert figures['recent'][0]['name']=='Tea'
        both=await call('report?scope=all')
        assert len(both['stores'])==2 and both['gross_profit_npr']==6.5
        assert both['top_sellers']==[['Tea',2]] and both['stock_units']==10
        assert (await call('report?scope=named&name=West'))['sales_npr']==0
        assert 'error' in await call('report?scope=named&name=other')
        report=(await call('stores'))['stores'][0]
        assert report['sales']==2250 and report['units']==2 and report['value']==11250
        await call('team',dict(staff,preset='manager',username='lead'))
        members=await call('access')
        clerk=next(x for x in members if x['username']=='staff')
        assert await login('staff')==home
        await call('notes',status=403)
        await call('notes',note,403)
        assert [s['id'] for s in await call('stores?names=1')]==[home]
        await call('report?scope=all',status=403)
        state=(await call('session?bootstrap=1'))['state']
        assert not state['payload']['bills']
        sale=dict(action='sale',revision=state['revision'],lines=[dict(id=1,name='Tea',unit='box',qty=1,price=12.5)],
                  requestId=str(uuid.uuid4()),discountPercent=0,method='Cash',received='')
        await call('register',dict(sale,discountPercent=5),403)
        await call('register',dict(sale,lines=[dict(sale['lines'][0],price=1)]),409)
        await call('register',dict(sale,action='void'),403)
        await call('register',sale)
        assert await login('lead')==home
        assert (await call('session'))['can_stock']
        await call('access',status=403)
        await login('main')
        assert await call('notes')==[note]
        assert await call('notes',dict(subject='Supplier',forget=True))==[]
        await call('stores',dict(id=west))
        await current()
        sale.update(revision=(await call('workspace'))['revision'],requestId=str(uuid.uuid4()))
        await call('register',sale)
        await login('main')
        reports=(await call('stores'))['stores']
        assert [(s['sales'],s['bills'],s['value']) for s in reports]==[(3500,2,10000),(1250,1,0)]
        assert (await call('workspace'))['payload']['items'][0]['stock']==8
        await call('access',dict(clerk,store_id=outsider),403)
        await call('access',dict(clerk,branches=[outsider]),403)
        await call('access',dict(clerk,branches=[west],permissions={'discount':True}))
        await login('lead')
        view=await call('stores')
        await call('configure',dict(action='rates',rates=[5,7.5,101],revision=view['revision']),422)
        await call('configure',dict(action='rates',rates=[5,7.5],revision=view['revision']))
        view=await call('stores')
        await call('configure',dict(action='price',id=1,price=14,revision=view['revision']))
        await login('staff')
        await call('configure',dict(action='price'),403)
        await call('configure',dict(action='rates'),403)
        state=await call('workspace')
        assert state['payload']['discountRates']==[5,7.5] and state['payload']['items'][0]['price']==14
        sale.update(lines=[dict(sale['lines'][0],price=14)],revision=state['revision'],requestId=str(uuid.uuid4()))
        await call('register',dict(sale,discountPercent=7.51),403)
        paid=await call('register',dict(sale,discountPercent=7.5))
        assert paid['payload']['bills'][0]['discount']==1.05
        await call('stores',dict(id=west))
        await current()
        assert (await call('workspace'))['payload']['discountRates']==[]
        await call('stores',dict(action='create',name='No'),403)
        await login('main')
        await call('access',dict(clerk,permissions={'void':True}))
        await login('staff')
        view=await call('stores')
        assert len(view['stores'])==1
        bill=view['receipts'][0]
        await call('register',dict(action='void',revision=view['revision'],index=bill['index'],
                                  billTime=bill['time'],requestId=str(uuid.uuid4())))
        assert (await call('workspace'))['payload']['items'][0]['stock']==8
        await login('main')
        await call('access',dict(clerk,store_id=west,can_stock=True,can_sell=False))
        assert await login('staff')==west
        await call('workspace',status=403)
        await call('access',status=403)
        await call('stores',dict(id=home),403)
        await call('move',move,403)
        view=await call('stores')
        assert len(view['stores'])==1 and 'sales' not in view['stores'][0]
        await call('move',dict(move,kind='receive',destination=None,revision=view['revision']))
        await login('main')
        token=await call('access',dict(action='reset',id=clerk['id']))
        await call('auth',dict(mode='login',username='staff',password=password),403)
        recover=dict(mode='recover',username='staff',password=secrets.token_urlsafe(),code=token['code'])
        await call('auth',recover)
        assert await current()==west
        await call('auth',recover,403)
        await login('main')
        await call('password',dict(current=password,password=secrets.token_urlsafe()))
        await call('session',status=401)
        print('Branch boundaries, transfers, reporting, stock-only access and resets passed')


asyncio.run(check())
