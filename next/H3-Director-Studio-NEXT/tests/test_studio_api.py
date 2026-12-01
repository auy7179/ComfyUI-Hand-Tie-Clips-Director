import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from aiohttp import web
from aiohttp.test_utils import AioHTTPTestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
m = importlib.import_module(ROOT.name + '.studio_api')


class APITest(AioHTTPTestCase):
    async def get_application(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        routes = web.RouteTableDef()
        m.register(routes, self.tmp.name)
        app = web.Application()
        app.add_routes(routes)
        return app

    async def call(self, action, status=200, **fields):
        r = await self.client.post(m.ROUTE, json={'action': action, **fields}, headers={'X-Director-Next': '1'})
        self.assertEqual(r.status, status, await r.text())
        self.assertEqual(r.headers['Cache-Control'], 'no-store')
        return await r.json()

    async def test_local_guard(self):
        for headers in ({}, {'X-Director-Next':'1', 'Origin':'https://evil.example'}, {'X-Director-Next':'1','Host':'evil.example'}, {'X-Director-Next':'1','Sec-Fetch-Site':'cross-site'}):
            r = await self.client.post(m.ROUTE, json={'action':'list'}, headers=headers)
            self.assertEqual(r.status, 403)
        r = await self.client.get(m.ROUTE)
        self.assertEqual(r.status, 405)

    async def test_production_isolation(self):
        film = (await self.call('create', id='film-a', mode='film'))['result']
        mv = (await self.call('create', id='song-a', mode='mv'))['result']
        film['brief'] = 'เจย์กับนนท์ 20 วิ'
        film['refs'] = [{'id':'a','asset_id':'jay'}]
        film['settings']['title'] = 'บาร์'
        film = (await self.call('save', production=film, expected_revision=0))['result']
        rows = (await self.call('list'))['result']['productions']
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['title'], 'บาร์')
        await self.call('save', status=400, production=film, expected_revision=0)
        await self.call('restore', id='film-a', expected_revision=1)
        self.assertEqual((await self.call('read', id='song-a'))['result'], mv)
        self.assertEqual((await self.call('read', id='film-a'))['result']['brief'], '')

    async def test_errors_and_probe(self):
        await self.call('create', status=400, id='../outside', mode='film')
        await self.call('read', status=404, id='missing')
        await self.call('queue', status=400)
        q=(await self.call('probe', object_info={}))['result']
        self.assertEqual(q['schema_status'],'missing')
        self.assertFalse(q['queue_allowed'])
        (Path(self.tmp.name)/'bad.json').write_text('bad')
        rows=(await self.call('list'))['result']
        self.assertEqual(rows['warnings'],['Unreadable production: bad'])
        self.assertEqual(rows['productions'],[])

if __name__ == '__main__': unittest.main()
