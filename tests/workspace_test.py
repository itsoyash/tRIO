"""Run only with a disposable, empty PostgreSQL database."""
import os
from pathlib import Path
import sys
import unittest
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
