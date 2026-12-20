"""Owner reporting and stock movements for explicitly assigned branches."""
from datetime import datetime, timedelta, timezone
import time
import uuid

from psycopg.types.json import Jsonb
from accounts import label
from register import Conflict, MAX_SAFE, paisa, quantity

NEPAL = timezone(timedelta(hours=5, minutes=45))


def summary(store, data, start):
    items = [x for x in data['items'] if not x.get('archived')]
    sales = units = count = 0
    demand = {}
    for bill in data['bills']:
        if bill.get('voided') or bill['time'] < start:
            continue
        count += 1
        sales -= paisa(bill.get('discount') or 0)
        for line in bill['lines']:
            sales += paisa(line['price'])*line['qty']
            units += line['qty']
            demand[line['id']] = demand.get(line['id'],0)+line['qty']
    missed = 0
    for row in data['requests']:
        if row['time'] >= start:
            missed += row['qty']
            demand[row['id']] = demand.get(row['id'],0)+row['qty']
    names = {x['id']:x['name'] for x in data['items']}
    return dict(id=store,name=data.get('shop',{}).get('name') or store[:8],
                sales=sales,bills=count,units=units,missed=missed,
                top=names.get(max(demand,key=demand.get)) if demand else None,
                products=len(items),out=sum(x['stock']==0 and not x.get('stockPending') for x in items),pending=sum(bool(x.get('stockPending')) for x in items),
                low=sum(0<x['stock']<=int(x.get('minimum') or 0) for x in items),
                value=sum(paisa(x['price'])*x['stock'] for x in items))


def overview(service,user,active,days):
    if days not in (1,7,30,90):
        raise ValueError
    start = datetime.now(NEPAL).replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=days-1)
    stores = []
    for store in [user['store_id'],*user['branches']]:
        ws = service.workspace({'store_id':store})
        with ws.connection() as conn:
            row = conn.execute("""SELECT revision,jsonb_build_object(
                'items',COALESCE((SELECT jsonb_agg(x-'photo'-'vector') FROM jsonb_array_elements(payload->'items') AS x),'[]'),
                'bills',payload->'bills','requests',payload->'requests',
                'shop',jsonb_build_object('name',payload->'shop'->'name'),
                'discountRates',payload->'discountRates','movements',payload->'movements') AS data FROM workspaces WHERE store_id=%s""",(store,)).fetchone()
        data = row['data']
        if user['role']=='owner':
            stores.append(summary(store,data,int(start.timestamp()*1000)))
        else:
            stores.append(dict(id=store,name=data['shop']['name']))
        if store==active:
            inventory = [{k:x.get(k) for k in ('id','name','sku','unit','stock','stockPending','minimum','shelf','price')}
                         for x in data['items'] if not x.get('archived')]
            revision = row['revision']
            history = data['movements'] or []
            rates = data['discountRates'] or []
            receipts = []
            if user['role']!='owner':
                if not user['can_stock']:
                    history = []
                    if not user['permissions'].get('price'):
                        inventory = []
                if user['permissions'].get('void'):
                    receipts = [dict(index=i,time=b['time'],number=len(data['bills'])-i,
                        total=sum(paisa(l['price'])*l['qty'] for l in b['lines'])-paisa(b.get('discount') or 0))
                        for i,b in enumerate(data['bills']) if not b.get('voided')][:100]
    return dict(stores=stores,items=inventory,revision=revision,history=history[:50],rates=rates,receipts=receipts)


def move(service,user,active,body):
    owner = user['role']=='owner'
    if not owner and not user['can_stock']:
        raise PermissionError
    dest = body.get('destination')
    if dest and (dest==active or dest not in [user['store_id'],*user['branches']]):
        raise PermissionError
    amount = quantity(body['quantity'])
    reason = label(body['reason'])
    kind = body['kind']
    if kind not in ('receive','remove','transfer') or bool(dest)!=(kind=='transfer'):
        raise ValueError
    with service.home.connection() as conn:
        def select_store(sid):
            conn.execute("SELECT set_config('pasal.store',%s,true)",(sid,))
        # Lock both branches in a stable order. Any failure rolls back both sides.
        states = {}
        for sid in sorted([active,dest] if dest else [active]):
            select_store(sid)
            states[sid] = conn.execute("SELECT revision,payload FROM workspaces WHERE store_id=%s FOR UPDATE",
                                        (sid,)).fetchone()
            if not states[sid]:
                raise PermissionError
        if states[active]['revision']!=body['revision']:
            raise Conflict
        def find(sid,match):
            found = [x for x in states[sid]['payload']['items'] if not x.get('archived') and match(x)]
            if len(found)!=1:
                raise Conflict
            return found[0]
        src = find(active,lambda x:x['id']==body['id'])
        changes = [(active,src,amount if kind=='receive' else -amount)]
        if dest:
            sku = (src.get('sku') or '').strip().lower()
            if not sku:
                raise Conflict
            target = find(dest,lambda x:(x.get('sku') or '').strip().lower()==sku and x['unit']==src['unit'])
            changes.append((dest,target,amount))
        stamp = time.time_ns()//1_000_000
        for sid,item,delta in changes:
            select_store(sid)
            item['stock'] += delta
            item.pop('stockPending',None)
            if not 0<=item['stock']<=MAX_SAFE:
                raise Conflict
            data = states[sid]['payload']
            other = active if sid==dest else dest
            peer = states[other]['payload']['shop']['name'] if other else None
            data.setdefault('movements',[]).insert(0,dict(time=stamp,actor=user['display_name'],kind=kind,
                item=item['name'],sku=item.get('sku'),delta=delta,balance=item['stock'],reason=reason,peer=peer))
            product = uuid.uuid5(uuid.UUID(sid),str(item['id']))
            if not conn.execute("UPDATE products SET stock=%s WHERE store_id=%s AND id=%s",
                                (item['stock'],sid,product)).rowcount:
                raise Conflict
            conn.execute("UPDATE workspaces SET payload=%s,revision=revision+1 WHERE store_id=%s",
                         (Jsonb(data),sid))
