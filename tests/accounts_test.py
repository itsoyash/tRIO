"""Use a disposable database migrated by workspace_test.py."""
import os
from pathlib import Path
import secrets
import sys
import unittest
import psycopg

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
from accounts import Accounts
from create_store import provision
from workspace import Workspace


class AccountsTest(unittest.TestCase):
    def test_registration(self):
        home = Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Original'))
        data = dict(items=[],requests=[],recent=[],bills=[],shop={'name':'Original'})
        home.write(0,data)
        service = Accounts(home)
        form = dict(username='asha',display_name='Asha',password=secrets.token_urlsafe())
        owner = service.create(form,claim=True)
        self.assertEqual(home.read()['payload'],data)
        self.assertEqual(service.authenticate(form),owner)
        self.assertNotIn('password_hash',owner)
        with self.assertRaises(PermissionError):
            service.authenticate(dict(form,password=secrets.token_urlsafe()))
        with self.assertRaises(psycopg.errors.UniqueViolation):
            service.create(dict(form,username='other'),claim=True)
        new = service.create(dict(form,shop='New',username='new'))
        self.assertEqual(service.workspace(new).read()['payload']['shop']['name'],'New')
        clerk = service.create(dict(form,username='clerk',role='owner'),owner=owner)
        self.assertEqual(clerk['role'],'cashier')
        self.assertEqual(clerk['store_id'],owner['store_id'])
        self.assertEqual(service.staff(new,clerk['id']),[])
        self.assertEqual(service.get(clerk['id']),clerk)
        with self.assertRaises(PermissionError):
            service.staff(clerk)
        code = service.issue_recovery(clerk,form['password'])
        updated = dict(username='clerk',code=code,password=secrets.token_urlsafe())
        recovered = service.recover(updated)
        self.assertEqual(recovered['credential_version'],1)
        self.assertEqual(service.authenticate(updated),recovered)
        with self.assertRaises(PermissionError):
            service.recover(updated)
        with self.assertRaises(PermissionError):
            service.authenticate(dict(form,username='clerk'))
        service.staff(owner,clerk['id'])
        self.assertIsNone(service.get(clerk['id']))


if __name__ == '__main__':
    unittest.main()
