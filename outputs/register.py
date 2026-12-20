"""Pilot POS rules. Caller owns the transaction and supplies a locked workspace."""
import hashlib
import json
import time
import uuid
from decimal import Decimal


class Conflict(Exception):
    pass


MAX_SAFE = 2**53 - 1


def paisa(value):
    amount = Decimal(str(value)) * 100
    if not amount.is_finite() or not 0 <= amount <= MAX_SAFE or amount != int(amount):
        raise ValueError
    return int(amount)


def quantity(value):
    if type(value) is not int or not 0 < value <= MAX_SAFE:
        raise ValueError
    return value


def sale(data, request):
    lines = request['lines']
    if not isinstance(lines, list) or not lines:
        raise ValueError
    items = {x['id']: x for x in data['items'] if not x.get('archived')}
    snapshot, changed = [], {}
    gross = 0
    for line in lines:
        key = line['id']
        qty = quantity(line['qty'])
        if type(key) is not int or key in changed:
            raise ValueError
        item = items.get(key)
        if not item or item['stock'] < qty:
            raise Conflict
        if any(line[k] != item[k] for k in ('name','price','unit')):
            raise Conflict
        gross += paisa(item['price']) * qty
        snapshot.append({k:item[k] for k in ('id','name','np','roman','unit','price','unitCost')
                         if k in item} | {'qty':qty})
        item['stock'] -= qty
        changed[key] = item['stock']

    rate = paisa(request['discountPercent'] or 0)  # hundredths of a percent
    method = request['method']
    if gross > MAX_SAFE or rate > 10000 or method not in ('Cash','QR','Card'):
        raise ValueError
    discount = (gross * rate + 5000) // 10000
    due = gross - discount
    paid = due
    if method == 'Cash' and request['received'] != '':
        paid = paisa(request['received'])
    if paid < due:
        raise ValueError
    info = {}
    for field in ('phone','customer','cashier'):
        value = request.get(field,'')
        if not isinstance(value,str) or len(value)>500:
            raise ValueError
        info[field] = value.strip()
    if not data.get('profile',{}).get('asCashier'):
        data['cashier'] = info['cashier']
    shop = {k:v for k,v in data.get('shop',{}).items() if k not in ('logo','qr','qrAlt','qrLabel','qrAltLabel')}
    bill = dict(info, operator=request.get('operator'), time=time.time_ns()//1_000_000, lines=snapshot, shop=shop,
                method=method, discount=discount/100, paid=paid/100, change=(paid-due)/100)
    data['bills'].insert(0,bill)
    return 0, changed


def void(data, request):
    index = request['index']
    if type(index) is not int or not 0 <= index < len(data['bills']):
        raise Conflict
    bill = data['bills'][index]
    if bill.get('voided') or bill['time'] != request['billTime']:
        raise Conflict
    items = {x['id']: x for x in data['items'] if not x.get('archived')}
    changed = {}
    for line in bill['lines']:
        item = items.get(line['id'])
        if not item or (line.get('unit') and line['unit'] != item['unit']):
            raise Conflict
        item['stock'] = quantity(item['stock'] + quantity(line['qty']))
        changed[item['id']] = item['stock']
    bill['voidedBy'] = request.get('operator')
    bill['voided'] = time.time_ns()//1_000_000
    return index, changed


def apply(state, request):
    """Return the original receipt on identical retries, even after another sale."""
    key = str(uuid.UUID(str(request['requestId'])))
    digest = hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
    data = state['payload']
    if not data:
        raise Conflict
    for i, bill in enumerate(data['bills']):
        for field in ('saleRequest','voidRequest'):
            marker = bill.get(field)
            if marker and marker['id'] == key:
                if marker['digest'] != digest:
                    raise Conflict
                return i, {}
    if type(request['revision']) is not int or request['revision'] != state['revision']:
        raise Conflict
    action = request['action']
    if action not in ('sale','void'):
        raise ValueError
    index, changes = (sale if action=='sale' else void)(data, request)
    data['bills'][index][action+'Request'] = dict(id=key,digest=digest)
    return index, changes
