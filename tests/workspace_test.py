"""Run only with a disposable, empty PostgreSQL database."""
import os
from pathlib import Path
import sys
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'outputs'))
from create_store import provision
from workspace import Workspace, Conflict


class ShopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        admin = os.environ['PASAL_TEST_DSN']
        with psycopg.connect(admin, autocommit=True) as conn:
            for path in sorted((ROOT/'db').glob('*.sql')):
                conn.execute(path.read_text(encoding='utf-8-sig'))
        cls.shop = Workspace(**provision(admin,'Test East'))
        cls.other = Workspace(**provision(admin,'Test West'))

    def test_register(self):
        shop = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Register'))
        rice = dict(id=1, sku='A', name='Rice', price=90.25, stock=1, unit='kg')
        shop.write(0,dict(items=[rice], bills=[], requests=[], recent=[]))
        line = dict(id=1, name='Rice', price=90.25, unit='kg', qty=1)
        request = dict(action='sale', requestId=str(uuid.uuid4()), revision=1,
                       lines=[line], method='Cash', received='100', discountPercent='10')
        for bad in (dict(received='10'), dict(lines=[line,line]), dict(discountPercent='101'),
                    dict(lines=[dict(line,qty=-1)])):
            with self.assertRaises(ValueError):
                shop.register(request | bad)
        with self.assertRaises(Conflict):
            shop.register(request | dict(lines=[dict(line,price=1)]))
        self.assertEqual(shop.read()['revision'],1)
        # Two independent connections try to sell the last unit.
        attempts = [request, request | dict(requestId=str(uuid.uuid4()))]
        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(shop.register, r) for r in attempts]
        self.assertEqual(sum(isinstance(j.exception(),Conflict) for j in jobs),1)
        winner = next(r for r,j in zip(attempts,jobs) if not j.exception())
        result = shop.register(winner)
        self.assertEqual(result['revision'],2)
        bill, = result['payload']['bills']
        self.assertEqual((bill['discount'],bill['change']),(9.03,18.78))
        self.assertEqual(shop.lookup('A')[0]['stock'],0)
        with self.assertRaises(ValueError):
            shop.write(2,result['payload'] | dict(bills=[]))
        with self.assertRaises(Conflict):
            shop.register(winner | dict(received='200'))
        undo = dict(action='void',requestId=str(uuid.uuid4()),revision=2,index=0,
                    billTime=bill['time'])
        self.assertEqual(shop.register(undo)['revision'],3)
        self.assertEqual(shop.register(undo)['revision'],3)
        with self.assertRaises(Conflict):
            shop.register(undo | dict(requestId=str(uuid.uuid4()),revision=3))
        self.assertEqual(shop.lookup('A')[0]['stock'],1)

    def test_transaction(self):
        s = self.shop
        rice = dict(id=1, sku='A', name='Rice', np='चामल', price=90.25, stock=3, unit='kg')
        data = dict(items=[rice], bills=[], requests=[], recent=[])
        self.assertEqual(s.write(0,data),{'revision':1})
        self.assertEqual(s.lookup('चामल')[0]['price_paisa'],9025)
        self.assertFalse(self.other.lookup('A'))
        wrong_login = Workspace(self.other.dsn, str(s.store), s.principal)
        with self.assertRaises(PermissionError):
            wrong_login.read()
        rice['stock'] = 2
        with self.assertRaises(Conflict):
            s.write(0,data)
        self.assertEqual(s.lookup('A')[0]['stock'],3)
        data['items'].append(dict(rice,id=2))
        with self.assertRaises(psycopg.errors.UniqueViolation):
            s.write(1,data)
        self.assertEqual(s.read()['revision'],1)
        data['items'].pop()
        s.write(1,data)
        self.assertEqual(s.lookup('Rice')[0]['stock'],2)
        self.assertEqual(s.read()['payload'],data)


if __name__ == '__main__':
    unittest.main()
