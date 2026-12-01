import copy
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
f = importlib.import_module(ROOT.name + '.foundation')
b = importlib.import_module(ROOT.name + '.bridge')

class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = f.Store(self.tmp.name)
        self.p = self.store.create('bar','film')

    def test_isolation_reload_restore(self):
        mv = self.store.create('song','mv')
        sw = self.store.create('swap','swap')
        mv['refs'] = [{'id':'nont','asset_id':'nont-face'}]
        mv['draft'] = {'song':'fixture.flac'}
        mv = self.store.save(mv,0)
        self.p['brief'] = 'เจย์เจอนนท์ 20 วิ'
        self.p['chat'] = [{'text':'สวัสดี'}]
        self.p['refs'] = [{'id':'jay','asset_id':'jay-face'}]
        p = self.store.save(self.p,0)
        other = f.Store(self.tmp.name)
        self.assertEqual(other.read('bar'),p)
        self.assertEqual(other.read('song'),mv)
        self.assertEqual(other.read('swap'),sw)
        restored = other.restore('bar',1)
        self.assertEqual(restored['brief'],'')
        self.assertEqual(restored['revision'],2)
        self.assertEqual(other.read('song'),mv)
        self.assertEqual(other.restore('bar',2)['brief'],p['brief'])

    def test_stale_and_cross_request(self):
        stamp = f.request_stamp(self.p,'write-a')
        p = self.store.save(self.p,0)
        with self.assertRaisesRegex(ValueError,'stale'): self.store.save(self.p,0)
        with self.assertRaisesRegex(ValueError,'stale'): f.assert_current(p,stamp,'write-a')
        with self.assertRaisesRegex(ValueError,'cross'): f.assert_current(f.new_production('mv','mv'),stamp,'write-a')
        with self.assertRaisesRegex(ValueError,'stale'): f.assert_current(self.p,stamp,'write-b')
        f.assert_current(self.p,stamp,'write-a')

    def test_lock_and_duplicate(self):
        with self.store.locked('bar'):
            with self.assertRaises(FileExistsError): self.store.save(self.p,0)
        with self.assertRaisesRegex(ValueError,'exists'): self.store.create('bar','mv')
        self.assertEqual(self.store.read('bar'),self.p)

    def test_schema_and_ids(self):
        for bad in ('../evil','a/b','A','',None):
            with self.subTest(bad=bad), self.assertRaises(ValueError): f.new_production(bad,'film')
        for field,value in [('schema',2),('revision',True),('brief',7),('refs',[{'id':'a','asset_id':'x'},{'id':'a','asset_id':'y'}]),('settings',{'x':float('nan')})]:
            with self.subTest(field=field), self.assertRaises(ValueError): f.validate({**self.p,field:value})
        with self.assertRaisesRegex(ValueError,'immutable'): self.store.save({**self.p,'mode':'mv'},0)

    def test_backup_revision_and_unicode(self):
        p=self.store.save({**self.p,'brief':'พูด “รักนะ”'},0)
        self.assertEqual(self.store.read('bar')['brief'],'พูด “รักนะ”')
        with self.assertRaisesRegex(ValueError,'stale'): self.store.restore('bar',0)
        self.assertEqual(self.store.read('bar'),p)

class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.p=f.new_production('bar','film')
        self.schema={'HandTieClips':{'input':{'required':{k:['STRING'] for k in b.WIRES+b.PLAN_FIELDS}},'output':['IMAGE','AUDIO','STRING','IMAGE']}}
        self.graph={str(i):{'class_type':'FixtureLoader','inputs':{}} for i in range(1,5)}
        self.graph['5']={'class_type':'HandTieClips','inputs':{**{k:[str(i),0] for i,k in enumerate(b.WIRES,1)},'seed':42,'pin_mech':'motion_context','shot_plan':'old','ref_plan':'old','cache_hops':'on'}}
        self.graph['6']={'class_type':'FixtureSave','inputs':{'images':['5',0],'audio':['5',1]}}
        self.shots={'shots':[{'beat':'JAY looks at NONT','duration':'10 s'},{'beat':'NONT reacts','duration':'11 s','refs':[]}]}
        self.refs={'refs':[]}

    def export(self): return b.export_candidate(self.p,self.graph,'5',self.schema,self.shots,self.refs)

    def test_schema_probe(self):
        self.assertEqual(b.probe({})['schema_status'],'missing')
        self.assertFalse(b.probe(self.schema)['queue_allowed'])
        self.assertEqual(b.probe(self.schema)['installed_revision'],'unknown')
        del self.schema['HandTieClips']['input']['required']['vae']
        self.assertEqual(b.probe(self.schema)['missing'],['vae'])
        with self.assertRaises(ValueError): self.export()

    def test_graph_copy_and_mixed(self):
        before=copy.deepcopy(self.graph)
        candidate=self.export()
        self.assertEqual(before,self.graph)
        self.assertEqual(candidate['graph']['6'],before['6'])
        result=candidate['graph']['5']['inputs']
        for k in before['5']['inputs']:
            if k not in b.PLAN_FIELDS: self.assertEqual(result[k],before['5']['inputs'][k])
        self.assertEqual(json.loads(result['shot_plan']),self.shots)
        self.assertNotIn('refs',json.loads(result['shot_plan'])['shots'][0])
        self.assertEqual(json.loads(result['shot_plan'])['shots'][1]['refs'],[])
        self.assertFalse(candidate['queue_allowed'])
        b.assert_fresh(candidate,self.p,self.graph,self.schema)
        self.shots['shots']=self.shots['shots'][:1]
        self.assertEqual(len(json.loads(self.export()['graph']['5']['inputs']['shot_plan'])['shots']),1)

    def test_stale_dependencies(self):
        c=self.export()
        for p,g,s in [({**self.p,'revision':1},self.graph,self.schema),(self.p,{**self.graph,'7':{}},self.schema),(self.p,self.graph,{'HandTieClips':{**self.schema['HandTieClips'],'output':[]}})]:
            with self.assertRaisesRegex(ValueError,'stale'): b.assert_fresh(c,p,g,s)
        c['graph']['5']['inputs']['seed']=7
        with self.assertRaisesRegex(ValueError,'candidate changed'): b.assert_fresh(c,self.p,self.graph,self.schema)

    def test_wire_and_mode(self):
        self.p['mode']='mv'
        with self.assertRaisesRegex(ValueError,'only film'): self.export()
        self.p['mode']='film'
        self.graph['5']['inputs']['model']=['99',0]
        with self.assertRaisesRegex(ValueError,'missing wire'): self.export()

    def test_refs_and_restart(self):
        self.shots['shots'][1]['refs']=['unknown']
        with self.assertRaisesRegex(ValueError,'shot ref'): self.export()
        self.shots['shots'][1].update(refs=[],anchor='restart')
        with self.assertRaisesRegex(ValueError,'restart'): self.export()
        self.refs={'refs':[{'tag':'product','shots':[2],'members':[0,2]}]}
        self.shots['shots'][1].update(refs=['product'],directives={'join':'hard_cut'})
        self.assertFalse(self.export()['queue_allowed'])
        self.refs['refs'][0]['members']=[]
        with self.assertRaisesRegex(ValueError,'member subset'): self.export()

    def test_static_timing(self):
        self.assertEqual(b.estimate_baseline([10,11],'0.9 s')['frames'],481)
        self.assertEqual(b.estimate_baseline([7,6,7],'0.9 s')['frames'],447)
        self.assertEqual(b.estimate_baseline([10,10],'0.9 s')['frames'],464)
        self.assertEqual(b.estimate_baseline([10],'0.9 s')['seconds_fraction'],[81,8])
        self.assertEqual(b.estimate_baseline([10,11],'0.9 s')['status'],'static_estimate')
        for x in b.FRAME_TABLE.values(): self.assertEqual(x%17,5)
        with self.assertRaises(ValueError): b.estimate_baseline([4],'0.9 s')

if __name__=='__main__': unittest.main()
