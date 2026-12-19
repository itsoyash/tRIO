"""Round trip a shop between isolated PostgreSQL workspaces."""
import os
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'outputs'))
from shop_backup import Accounts, Workspace, Conflict, InvalidToken, export, inspect, owner_workspace
from create_store import provision


class BackupTest(unittest.TestCase):
    def test_transfer(self):
        service = Accounts(Workspace(**provision(os.environ['PASAL_TEST_DSN'],'Fixture')))
        form = dict(username='owner',display_name='Owner',shop='Test',password=secrets.token_urlsafe())
        owner = service.create(form)
        source = owner_workspace(service,form)
        destination = service.workspace(service.create(dict(form,username='new',shop='New')))
        cashier = dict(form,username='cashier')
        service.create(cashier,owner=owner)
        with self.assertRaises(PermissionError):
            owner_workspace(service,cashier)
        data = source.read()['payload']
        product = dict(id=12,name='Tea',np='चिया',price=45.25,sku='T',unit='box',stock=5)
        data['items'].append(dict(product,photo='data:image/png;base64,iVBORw0KGgo='))
        data['requests'].append(dict(id=12,qty=1,time=100))
        source.write(1,data)
        request = dict(action='sale',revision=2,requestId=str(uuid.uuid4()),
                       lines=[dict(product,qty=2)],method='Cash',received='',discountPercent=0)
        bill = source.register(request)['payload']['bills'][0]
        source.register(dict(action='void',revision=3,requestId=str(uuid.uuid4()),
                             index=0,billTime=bill['time']))
        source.register(dict(request,revision=4,requestId=str(uuid.uuid4())))
        password = secrets.token_urlsafe(24)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'test.pasal'
            export(source,path,password)
            with self.assertRaises(FileExistsError):
                export(source,path,password)
            with self.assertRaises(InvalidToken):
                inspect(path,secrets.token_urlsafe())
            copy = inspect(path,password)['data']
            self.assertEqual(copy,source.read()['payload'])
            destination.restore_empty(copy)
            self.assertEqual(destination.read()['payload'],copy)
            self.assertEqual(destination.lookup('चिया')[0]['stock'],3)
            with self.assertRaises(Conflict):
                destination.restore_empty(copy)
            copy['bills'].clear()
            with self.assertRaises(ValueError):
                destination.write(2,copy)
            self.assertEqual(len(destination.read()['payload']['bills']),2)
            path.write_bytes(path.read_bytes()[:-30])
            with self.assertRaises(InvalidToken):
                inspect(path,password)


if __name__ == '__main__':
    unittest.main()
