import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
api = importlib.import_module(ROOT.name + '.studio_api')
f = importlib.import_module(ROOT.name + '.foundation')

class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.user = Path(self.tmp.name)
        self.root = self.user / 'director_next/productions'
        self.bank = self.user / 'default/htc_sandtie/ref_bank.json'
        self.registry = self.user / 'sandpies_th_en/character_registry.json'
        self.bank.parent.mkdir(parents=True)
        self.registry.parent.mkdir(parents=True)

    def write(self, bank, profiles):
        self.bank.write_text(json.dumps(bank, ensure_ascii=False), encoding='utf-8')
        self.registry.write_text(json.dumps(profiles, ensure_ascii=False), encoding='utf-8')

    def test_read_only_profiles_and_members(self):
        self.write({'items':[{'source':'refmod','file':'cast/JAY.safetensors','tag':'jay','role':'subject','members':[0,2],'voice':'jay.wav'}, {'source':'image','file':'outfit.png','tag':'outfit','role':'subject'}, {'file':'bar.png','role':'place'}]}, {'refmod:cast/JAY':{'asset_type':'identity','asset_name':'เจย์','voice_file':'jay-ref.wav','voice_mode':'timbre'}, 'image:outfit.png':{'asset_type':'wardrobe','owner':'jay'}})
        before = (self.bank.read_bytes(), self.registry.read_bytes())
        result = api.dispatch(self.root, {'action':'library'})
        jay, outfit, bar = result['assets']
        self.assertEqual((jay['label'],jay['role'],jay['members'],jay['voice_hint']),('เจย์','identity',[0,2],'jay-ref.wav'))
        self.assertEqual((outfit['role'],outfit['owner_hint'],bar['role']),('wardrobe','jay','background'))
        self.assertEqual(before,(self.bank.read_bytes(), self.registry.read_bytes()))
        self.assertFalse(result['media_verified'])
        self.assertFalse(self.root.exists())
        self.assertEqual(api.read_library(self.root),result)

    def test_legacy_unsafe_duplicate_unknown(self):
        self.write([{'file':'a.png','role':'subject'},{'file':'a.png'},{'file':'../evil.png'},{'source':'refmod','file':'C:/evil'},{'file':'folder/unsafe.png'},{'file':'prop.png','role':'prop','members':[True]}],{})
        a,b = api.read_library(self.root)['assets']
        self.assertTrue(a['ambiguous'])
        self.assertEqual(a['role'],'unknown')
        self.assertEqual(b['role'],'prop')
        self.assertIsNone(b['members'])

    def test_missing_corrupt_symlink(self):
        result=api.read_library(self.root)
        self.assertEqual(result['assets'],[])
        self.assertEqual(len(result['warnings']),2)
        self.bank.write_text('bad')
        self.registry.write_text('{}')
        self.assertIn('Cannot read library',api.read_library(self.root)['warnings'][0])
        self.bank.unlink()
        other=self.user/'other.json';other.write_text('[{"file":"secret.png"}]')
        self.bank.symlink_to(other)
        self.assertEqual(api.read_library(self.root)['assets'],[])
        self.assertIn('Unsafe library path',api.read_library(self.root)['warnings'][0])

    def test_existing_p2_state_and_asset_snapshot(self):
        self.write([{'file':'jay.png','name':'JAY','role':'subject'}],{'image:jay.png':{'asset_type':'identity'}})
        store=f.Store(self.root); p=store.create('film-old','film');mv=store.create('mv-old','mv')
        p['refs']=[{'id':'test-jay','asset_id':'jay','label':'JAY'}];p['brief']='บรีฟเดิม';p=store.save(p,0)
        asset=api.read_library(self.root)['assets'][0];p['refs'].append({'id':'real-jay','asset_id':asset['asset_id'],'asset':asset,'owner_ref':None,'members':None,'member_header_checked':False});p=store.save(p,1)
        self.assertEqual(store.read('film-old'),p);self.assertEqual(store.read('mv-old'),mv)
        self.assertEqual(store.restore('film-old',2)['refs'],[{'id':'test-jay','asset_id':'jay','label':'JAY'}])

    def test_voice_conflict_and_freshness(self):
        self.write([{'source':'refmod','file':'jay','tag':'jay','voice':'NONT.mp3'}],{'refmod:jay':{'asset_type':'identity','voice_file':'JAY.mp3'}})
        a=api.read_library(self.root)['assets'][0]
        self.assertTrue(a['voice_conflict'])
        p=f.new_production('film-a','film');p['refs']=[{'id':'jay','asset_id':a['asset_id'],'asset':a,'label':'JAY','members':[0],'member_header_checked':True}]
        before=(self.bank.read_bytes(),self.registry.read_bytes())
        report=api.review_refs(self.root,p)
        self.assertTrue(any('voice metadata differs' in x for x in report['notes']))
        self.assertTrue(any('runtime not tested' in x for x in report['notes']))
        self.assertFalse(report['queue_allowed']);self.assertEqual(before,(self.bank.read_bytes(),self.registry.read_bytes()))
        self.write([{'source':'refmod','file':'jay','tag':'jay','voice':'JAY.mp3'}],{'refmod:jay':{'asset_type':'identity','voice_file':'JAY.mp3','voice_mode':'timbre'}})
        self.assertTrue(any('catalog changed' in x for x in api.review_refs(self.root,p)['issues']))

    def test_duplicate_preserves_original(self):
        store=f.Store(self.root);p=store.create('film-a','film');p['brief']='ภาษาไทย';p['refs']=[{'id':'jay','asset_id':'jay'},{'id':'wardrobe','asset_id':'wardrobe','owner_ref':'jay'}];p=store.save(p,0)
        copy=api.dispatch(self.root,{'action':'duplicate','id':'film-a','new_id':'film-b','expected_revision':1})
        self.assertEqual(copy['refs'],p['refs']);self.assertEqual(copy['brief'],p['brief']);self.assertEqual(copy['revision'],0)
        copy['brief']='changed';store.save(copy,0);self.assertEqual(store.read('film-a'),p)
        with self.assertRaises(ValueError):store.duplicate('film-a','film-c',0)
        with self.assertRaises(ValueError):store.duplicate('film-a','film-b',1)

    def test_shared_organization_cas_and_source_unchanged(self):
        self.write([{'file':'shirt.png','role':'prop'}],{'image:shirt.png':{'asset_type':'wardrobe'}})
        before=(self.bank.read_bytes(), self.registry.read_bytes())
        aid=api.read_library(self.root)['assets'][0]['asset_id']
        org=api.dispatch(self.root,{'action':'library_org'})
        self.assertFalse(self.root.exists())
        org['assets'][aid]={'group':'ชุดลำลอง','tags':['black','streetwear'],'favorite':True}
        org['collections']=[{'id':'daily','name':'Daily','asset_ids':[aid]}]
        saved=api.dispatch(self.root,{'action':'save_library_org','organization':org,'expected_revision':0})
        self.assertEqual(saved['revision'],1)
        self.assertEqual(api.read_organization(self.root),saved)
        with self.assertRaisesRegex(ValueError,'stale'):api.save_organization(self.root,org,0)
        p=f.Store(self.root).create('film','film');f.Store(self.root).create('mv','mv')
        self.assertEqual(api.read_organization(self.root),saved)
        self.assertEqual(p['refs'],[])
        self.assertEqual(before,(self.bank.read_bytes(),self.registry.read_bytes()))

    def test_organization_invalid_rows(self):
        org=api.read_organization(self.root)
        with self.assertRaises(ValueError):api.save_organization(self.root,{**org,'assets':{'../bad':{}}},0)
        aid='asset-'+'a'*32
        org['assets'][aid]={'group':'Casual','tags':['a','a'],'favorite':True}
        with self.assertRaises(ValueError):api.save_organization(self.root,org,0)
        self.assertEqual(api.read_organization(self.root)['revision'],0)

    def test_compiler_order_native_voice_and_subset(self):
        self.write([{'source':'refmod','file':'nont','tag':'nont','name':'NONT','voice':'NON.mp3'}, {'file':'jay.png','tag':'jay','name':'JAY'}, {'file':'shirt.png','tag':'shirt'}], {'refmod:nont':{'asset_type':'identity','voice_file':'NONT.mp3'},'image:jay.png':{'asset_type':'identity'},'image:shirt.png':{'asset_type':'wardrobe'}})
        a,b,c=api.read_library(self.root)['assets'];p=f.new_production('film-a','film')
        p['refs']=[{'id':k,'asset_id':x['asset_id'],'asset':x,'label':x['label']} for k,x in [('nont',a),('jay',b),('shirt',c)]]
        p['refs'][0]['members']=[2,0];p['refs'][2]['owner_ref']='jay'
        hdr={'nont':{'ok':True,'kind':'bundle','members':[{'index':i,'kind':'image','name':'JAY_'+str(i)} for i in range(3)],'voice':{'file':'NON.mp3'}}}
        before=(self.bank.read_bytes(),self.registry.read_bytes())
        r=api.dispatch(self.root,{'action':'compile_refs','production':p,'headers':hdr})
        self.assertFalse(r['errors']);self.assertFalse(r['queue_allowed']);self.assertEqual(r['ref_plan']['refs'][0]['members'],[0,2]);self.assertEqual(r['ref_plan']['refs'][0]['voice'],'NON.mp3');self.assertEqual(r['ref_plan']['refs'][2]['subject'],2);self.assertEqual(r['ref_plan']['subjects']['1']['name'],'NONT')
        p['refs'][0],p['refs'][1]=p['refs'][1],p['refs'][0];r=api.dispatch(self.root,{'action':'compile_refs','production':p,'headers':hdr});self.assertEqual([x['tag'] for x in r['ref_plan']['refs']],['jay','nont','shirt']);self.assertEqual(r['ref_plan']['refs'][2]['subject'],1)
        self.assertEqual(before,(self.bank.read_bytes(),self.registry.read_bytes()))
        p['refs'][1]['voice_review']='no_reference';r=api.dispatch(self.root,{'action':'compile_refs','production':p,'headers':hdr});self.assertIsNone(r['ref_plan']);self.assertTrue(any('inherited voice' in e for e in r['errors']))
        p['refs'][1]['voice_review']='unreviewed';p['refs'][1]['members']=[99];self.assertIsNone(api.dispatch(self.root,{'action':'compile_refs','production':p,'headers':hdr})['ref_plan'])
        self.assertIsNone(api.dispatch(self.root,{'action':'compile_refs','production':p,'headers':{}})['ref_plan'])

if __name__=='__main__': unittest.main()
