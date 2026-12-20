"""Owner-only PostgreSQL pilot. Never accept store or principal from the browser."""
import uuid
import re
from difflib import SequenceMatcher
from decimal import Decimal
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


from register import Conflict, apply, paisa


class Workspace:
    def __init__(self, dsn, store, principal):
        self.dsn = dsn
        self.store = uuid.UUID(store)
        self.principal = principal

    @contextmanager
    def connection(self):
        with psycopg.connect(self.dsn, connect_timeout=5, row_factory=dict_row) as conn:
            conn.execute("SELECT set_config('pasal.store',%s,true), "
                         "set_config('pasal.principal',%s,true)",
                         (str(self.store), self.principal))
            yield conn

    def notes(self, owner, change=None):
        """Private owner notes. A shop edit never replaces this column."""
        key = str(uuid.UUID(str(owner)))
        with self.connection() as conn:
            row = conn.execute("SELECT pico_notes FROM workspaces WHERE store_id=%s" +
                               (" FOR UPDATE" if change is not None else ""), (self.store,)).fetchone()
            if not row:
                raise PermissionError
            all_notes = row["pico_notes"]
            notes = all_notes.get(key, [])
            if change is None:
                return notes
            subject = change.get("subject") if isinstance(change, dict) else None
            if not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 60:
                raise ValueError
            subject = subject.strip()
            notes = [n for n in notes if n["subject"].casefold() != subject.casefold()]
            if change.get("forget") is not True:
                info = change.get("information")
                if not isinstance(info, str) or not 1 <= len(info.strip()) <= 240:
                    raise ValueError
                if len(notes) >= 20:
                    raise ValueError
                notes.append(dict(subject=subject, information=info.strip()))
            all_notes[key] = notes
            conn.execute("UPDATE workspaces SET pico_notes=%s WHERE store_id=%s",
                         (Jsonb(all_notes), self.store))
            return notes

    def read(self, known=None):
        with self.connection() as conn:
            row = conn.execute("""SELECT revision,
                CASE WHEN revision=%s THEN NULL ELSE payload END AS payload
                FROM workspaces WHERE store_id=%s""",(known,self.store)).fetchone()
            if not row:
                raise PermissionError
            return row

    def write(self, revision, data):
        return self._persist(revision, data, restoring=False)

    def restore_empty(self, data):
        # Only a newly registered, untouched shop may receive a snapshot.
        return self._persist(1, data, restoring=True)

    def _persist(self, revision, data, *, restoring):
        if type(revision) is not int or not isinstance(data, dict) or not all(
            isinstance(data.get(k), list) for k in ('items','bills','requests','recent')
        ):
            raise ValueError
        rows, seen = [], set()
        for item in data['items']:
            if not isinstance(item, dict) or type(item.get('id')) is not int or item['id'] in seen:
                raise ValueError
            seen.add(item['id'])
            if 'unitCost' in item:
                if type(item['unitCost']) not in (int,float):
                    raise ValueError
                paisa(item['unitCost'])
            if type(item.get('stock')) is not int or item['stock'] < 0:
                raise ValueError
            if item['stock']:
                item.pop('stockPending',None)
            if item.get('archived'):
                continue
            price = Decimal(str(item['price'])) * 100
            if not price.is_finite() or price < 0 or price != int(price):
                raise ValueError
            rows.append((self.store, uuid.uuid5(self.store, str(item['id'])),
                         item.get('sku') or None, item['name'], item.get('np'), item.get('roman'),
                         item['unit'], int(price), item['stock'], item.get('shelf'), item.get('bestBefore')))
        with self.connection() as conn:
            # Generic profile and catalog saves cannot create or rewrite receipts.
            current = conn.execute("""SELECT revision,payload
                FROM workspaces WHERE store_id=%s FOR UPDATE""",(self.store,)).fetchone()
            if not current or current['revision'] != revision:
                raise Conflict
            previous = current['payload'] or {}
            if restoring:
                blank = dict(items=[],recent=[],bills=[],requests=[],shop=previous.get('shop'))
                if previous != blank or set(blank['shop'] or {}) != {'name'}:
                    raise Conflict
            elif data['bills'] != (previous.get('bills') or []):
                raise ValueError
            if not restoring:
                data.pop('discountRates',None)
                if previous.get('discountRates'):
                    data['discountRates']=previous['discountRates']
                data.pop('movements',None)
                if previous.get('movements'):
                    data['movements'] = previous['movements']
            new = conn.execute("""UPDATE workspaces SET revision=revision+1, payload=%s
                WHERE store_id=%s AND revision=%s RETURNING revision""",
                (Jsonb(data), self.store, revision)).fetchone()
            if not new:
                raise Conflict
            conn.execute("DELETE FROM products WHERE store_id=%s", (self.store,))
            with conn.cursor() as cur:
                cur.executemany("""INSERT INTO products
                    (store_id,id,sku,name,nepali,roman,unit,price_paisa,stock,shelf,best_before)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", rows)
            return new

    def configure(self,user,body):
        owner = user['role']=='owner'
        action = body['action']
        if action not in ('price','rates') or not (owner or user['permissions'].get(action)):
            raise PermissionError
        if action=='price':
            state=self.read()
            if body['revision']!=state['revision']:
                raise Conflict
            item=next((x for x in state['payload']['items'] if x['id']==body['id'] and not x.get('archived')),None)
            if not item:
                raise Conflict
            item['price']=paisa(body['price'])/100
            return self.write(state['revision'],state['payload'])
        values=body['rates']
        if not isinstance(values,list) or len(values)>25:
            raise ValueError
        rates=sorted(set(paisa(x) for x in values))
        if rates and not 0<rates[0]<=rates[-1]<=10000:
            raise ValueError
        with self.connection() as conn:
            row=conn.execute("""UPDATE workspaces SET revision=revision+1,
                payload=jsonb_set(payload,'{discountRates}',%s)
                WHERE store_id=%s AND revision=%s RETURNING revision""",
                (Jsonb([n/100 for n in rates]),self.store,body['revision'])).fetchone()
            if not row:
                raise Conflict
            return row

    def register(self, request, user=None):
        with self.connection() as conn:
            state = conn.execute("""SELECT revision,payload FROM workspaces
                WHERE store_id=%s FOR UPDATE""", (self.store,)).fetchone()
            if not state:
                raise PermissionError
            if user and request['action']=='sale':
                rate=paisa(request['discountPercent'] or 0)
                allowed=state['payload'].get('discountRates',[])
                if rate and (user['role']!='owner' or allowed):
                    if (user['role']!='owner' and not user['permissions'].get('discount')) or rate not in [paisa(x) for x in allowed]:
                        raise PermissionError
            index, changes = apply(state, request)
            if changes:
                for key, stock in changes.items():
                    product = uuid.uuid5(self.store, str(key))
                    result = conn.execute("""UPDATE products SET stock=%s
                        WHERE store_id=%s AND id=%s AND NOT archived""",
                        (stock, self.store, product))
                    if result.rowcount != 1:
                        raise Conflict
                state['revision'] += 1
                conn.execute("""UPDATE workspaces SET revision=%s,payload=%s
                    WHERE store_id=%s""", (state['revision'], Jsonb(state['payload']),self.store))
            return dict(state, index=index)

    def _mark_pending(self,conn,rows):
        # Zero can mean a real count or an uncounted draft. Only check the JSON flag for zeroes.
        if any(r['stock']==0 for r in rows):
            ids=conn.execute("""SELECT item->>'id' AS key FROM workspaces,
                jsonb_array_elements(payload->'items') item WHERE store_id=%s
                AND item->'stockPending'='true'::jsonb""",(self.store,)).fetchall()
            pending={uuid.uuid5(self.store,x['key']) for x in ids}
            for row in rows:
                if row['id'] in pending and row['stock']==0:
                    row['stockPending']=True
        for row in rows:
            row.pop('id')
        return rows

    def product(self, item_id):
        if type(item_id) is not int:
            return []
        with self.connection() as conn:
            rows = conn.execute("""SELECT id,name,nepali,roman,sku,unit,price_paisa,stock,shelf,best_before
                FROM products WHERE store_id=%s AND id=%s AND NOT archived""",
                (self.store,uuid.uuid5(self.store,str(item_id)))).fetchall()

            return self._mark_pending(conn,rows)

    def report(self, days, recent, combined=None):
        """Owner voice tool. Only aggregate figures and selected catalog fields leave the server."""
        from datetime import datetime, timedelta, timezone
        if days not in (1,7,30):
            raise ValueError
        now = datetime.now(timezone(timedelta(hours=5,minutes=45)))
        start = now.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=days-1)
        with self.connection() as conn:
            data = conn.execute("""SELECT payload->'bills' AS bills,payload->'shop'->>'name' AS shop,
                (SELECT jsonb_agg(jsonb_build_object('id',x->'id','name',x->'name',
                'price',x->'price','stock',x->'stock','minimum',x->'minimum','pending',x->'stockPending'))
                FROM jsonb_array_elements(payload->'items') x
                WHERE NOT coalesce((x->>'archived')::boolean,false)) AS items
                FROM workspaces WHERE store_id=%s""",(self.store,)).fetchone()
        items = {x['id']:x for x in data['items'] or []}
        sales = cost = missing = bills = discounts = units = 0
        sold = {}
        for b in data['bills']:
            if b.get('voided') or not start.timestamp()*1000<=b['time']<=now.timestamp()*1000:
                continue
            bills += 1
            discounts += paisa(b.get('discount') or 0)
            for line in b['lines']:
                qty = line['qty']
                units += qty
                sales += paisa(line['price'])*qty
                sold[line['name']] = sold.get(line['name'],0)+qty
                if line.get('unitCost') is None:
                    missing += qty
                else:
                    cost += paisa(line['unitCost'])*qty
        sales -= discounts
        if combined is not None:
            combined.update(sold)
        low = [x['name'] for x in items.values() if 0<x['stock']<=int(x['minimum'] or 0)]
        return dict(shop=data['shop'],products=len(items),stock_units=sum(x['stock'] for x in items.values()),
                    pending=sum(bool(x['pending']) for x in items.values()),low_count=len(low),
                    days=days,timezone='Nepal',sales_npr=sales/100,discounts_npr=discounts/100,
                    gross_profit_npr=None if missing else (sales-cost)/100,units_missing_cost=missing,
                    bills=bills,units=units,top_sellers=sorted(sold.items(),key=lambda x:-x[1])[:5],
                    low_stock=low[:10],
                    sold_out_items=[x['name'] for x in items.values() if not x['stock'] and not x['pending']][:10],
                    out_of_stock=sum(not x['stock'] and not x['pending'] for x in items.values()),
                    recent=[items[i] for i in recent[:12] if type(i) is int and i in items])

    def lookup(self, term):
        if not isinstance(term, str) or not 1 <= len(term.strip()) <= 120:
            return []
        with self.connection() as conn:
            matches = conn.execute("""WITH q AS (SELECT lower(trim(%s::text)) AS term)
                SELECT id,name,nepali,roman,sku,unit,price_paisa,stock,shelf,best_before
                FROM products,q WHERE store_id=%s AND NOT archived AND
                (lower(sku)=term OR strpos(lower(name),term)>0 OR
                 strpos(lower(nepali),term)>0 OR strpos(lower(roman),term)>0)
                ORDER BY (lower(sku)=term) DESC NULLS LAST, name LIMIT 5""",
                (term,self.store)).fetchall()
            if matches or len(term.strip())<4:
                return self._mark_pending(conn,matches)
            # Speech can split compound names. Rank candidates without changing the catalog.
            words = [w for w in re.split(r'[\s.,?!।-]+',term.casefold()) if len(w)>=3]
            if not words:
                return []
            rows = conn.execute("""SELECT id,name,nepali,roman,sku,unit,price_paisa,stock,shelf,best_before
                FROM products WHERE store_id=%s AND NOT archived AND
                EXISTS(SELECT 1 FROM unnest(%s::text[]) w WHERE
                    strpos(lower(name),w)>0 OR strpos(lower(nepali),w)>0 OR strpos(lower(roman),w)>0)
                ORDER BY name LIMIT 100""",(self.store,words)).fetchall()
            self._mark_pending(conn,rows)
        phrase = ''.join(words)
        def score(row):
            return max(SequenceMatcher(None,phrase,''.join((row[k] or '').casefold().split())).ratio()
                       for k in ('name','nepali','roman'))
        ranked = sorted(((score(r),r) for r in rows),key=lambda x:-x[0])
        return [dict(r,possible_match=True) for s,r in ranked if s>=0.6][:5]
