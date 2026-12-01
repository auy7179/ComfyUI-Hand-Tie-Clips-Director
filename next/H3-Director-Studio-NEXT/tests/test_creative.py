import copy, importlib, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P.parent))
f=importlib.import_module(P.name+'.foundation');b=importlib.import_module(P.name+'.bridge');c=importlib.import_module(P.name+'.creative')
VOCAB={'fps':24,'durations':{str(k)+' s':v for k,v in b.FRAME_TABLE.items()},'overlaps':b.OVERLAPS}

def fixture():
    p=f.new_production('film-test','film');p['brief']='เจย์มองนนท์ พูด “คิดถึงนะ” 20 วิ ฮอปละไม่เกิน 12 วิ'
    catalog=[{'asset_id':'asset-jay','label':'JAY','source':'refmod','file':'jay','tag':'jay','role':'identity','description':'Thai man','voice_hint':'JAY.mp3','voice_bible':'JAY.mp3','voice_profile':'JAY.mp3'}, {'asset_id':'asset-nont','label':'NONT','source':'refmod','file':'nont','tag':'nont','role':'identity','description':'Thai man','voice_hint':'NON.mp3','voice_bible':'NON.mp3','voice_profile':'NONT.mp3'}, {'asset_id':'asset-coat','label':'Coat','source':'image','file':'coat.png','tag':'coat','role':'wardrobe','description':'Black coat'}]
    p['refs']=[{'id':'jay','asset_id':catalog[0]['asset_id'],'label':'JAY','asset':catalog[0],'members':[0,1,2], 'member_header_checked':True,'voice_trim':{'file':'JAY.mp3','start':.2,'end':2.5}},{'id':'nont','asset_id':catalog[1]['asset_id'],'label':'NONT','asset':catalog[1],'members':[0,1,2],'member_header_checked':True},{'id':'coat','asset_id':catalog[2]['asset_id'],'label':'Coat','asset':catalog[2],'owner_ref':'jay'}]
    headers={x:{'ok':True,'kind':'bundle','members':[{'index':0,'kind':'image'},{'index':1,'kind':'image'},{'index':2,'kind':'audio'}],'voice':{'file':v}} for x,v in [('jay','JAY.mp3'),('nont','NON.mp3')]}
    scene={'title':'A meeting','synopsis':'Two friends meet.','emotional_arc':'Nervous to warm.','beats':[{'seconds':5,'action':'@jay sees @nont.','camera':'Medium two shot','sound':'Room tone','dialogue':[],'refs':['jay','nont','coat']},{'seconds':5,'action':'@jay smiles.','camera':'Close-up','sound':'Room tone','dialogue':[{'speaker':'jay','text':'คิดถึงนะ'}],'refs':['jay','coat']},{'seconds':5,'action':'@nont reacts quietly.','camera':'Reaction','sound':'Room tone','dialogue':[],'refs':['nont']},{'seconds':5,'action':'@jay and @nont share a look.','camera':'Two shot','sound':'Room tone','dialogue':[],'refs':['jay','nont','coat']}],'member_choices':{'jay':[1],'nont':[0]}}
    settings={'url':'http://127.0.0.1:1234/v1','model':'fixture','total':None,'max_hop':None,'overlap':'0.9 s'}
    return p,catalog,headers,scene,settings

class CreativeTest(unittest.TestCase):
    def test_duration_and_endpoint(self):
        self.assertEqual(c.duration_hint('ซีนรวม 20 วิ ฮอปละไม่เกิน 12 วิ'),(20,12))
        self.assertEqual(c.duration_hint('ครึ่งนาที'),(30,None))
        self.assertEqual(c.duration_hint('นาทีครึ่ง'),(90,None))
        self.assertEqual(c.endpoint('http://192.168.8.224:1234/v1'),('192.168.8.224',1234))
        for bad in ('https://example.com:1234/v1','http://8.8.8.8:1234/v1','http://localhost:1234/evil','http://localhost:1234/v1?x=1','http://169.254.169.254:80/v1'):
            with self.assertRaises(ValueError): c.endpoint(bad)
    def test_audio_members_filtered_and_trim(self):
        p,cat,headers,scene,settings=fixture();r=b.compile_reference_preview(p,cat,headers)
        self.assertFalse(r['errors']);self.assertEqual(r['ref_plan']['refs'][0]['members'],[0,1]);self.assertEqual(r['ref_plan']['refs'][0]['voice_start'],.2);self.assertEqual(r['ref_plan']['refs'][0]['voice_end'],2.5);self.assertEqual(p['refs'][0]['members'],[0,1,2]);self.assertEqual(r['ref_plan']['refs'][1]['voice'],'NON.mp3')
        p['refs'][0]['voice_trim']['file']='NON.mp3';self.assertTrue(b.compile_reference_preview(p,cat,headers)['errors'])
    def test_write_scene_and_graph(self):
        p,cat,headers,scene,settings=fixture();before=copy.deepcopy(p)
        def complete(body):
            self.assertEqual(body['messages'][0]['role'],'system');self.assertEqual(body['model'],'fixture');self.assertIn('คิดถึงนะ',body['messages'][1]['content']);self.assertNotIn('voice_trim',body['messages'][1]['content']);return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(scene,ensure_ascii=False)}}]}
        result=c.write_scene(p,cat,headers,VOCAB,settings,complete=complete)
        self.assertEqual(p,before);self.assertFalse(result['queue_allowed']);self.assertFalse(result['blockers']);self.assertAlmostEqual(result['timing']['seconds'],20,delta=1)
        self.assertEqual(result['ref_plan']['refs'][0]['members'],[1]);self.assertEqual(result['ref_plan']['refs'][2]['subject'],1);self.assertTrue(any('<d>[Thai] คิดถึงนะ</d>' in sh['beat'] for sh in result['shot_plan']['shots']))
        p['draft']['creative']=result;graph={'5':{'class_type':'HandTieClips','inputs':{**{k:[str(i),0] for i,k in enumerate(b.WIRES,1)},'overlap':'0.9 s','shot_plan':'','ref_plan':''}},**{str(i):{'class_type':'Load','inputs':{}} for i in range(1,5)}};info={'HandTieClips':{'input':{'required':{k:['STRING'] for k in b.WIRES+b.PLAN_FIELDS}}}}
        original=copy.deepcopy(graph);exp=c.prepare_graph(p,graph,'5',info);self.assertEqual(graph,original);self.assertFalse(exp['queue_allowed']);self.assertEqual(json.loads(exp['graph']['5']['inputs']['shot_plan']),result['shot_plan'])
        graph['5']['inputs']['overlap']='0.2 s'
        with self.assertRaisesRegex(ValueError,'overlap'): c.prepare_graph(p,graph,'5',info)
        p['brief']='changed'
        with self.assertRaisesRegex(ValueError,'input changed'): c.prepare_graph(p,graph,'5',info)
    def test_rejects_wrong_speaker_and_dialogue(self):
        p,cat,headers,scene,settings=fixture();compiled=b.compile_reference_preview(p,cat,headers)
        for key,value in [('speaker','coat'),('text','你好'),('text','เปลี่ยนคำ')]:
            bad=copy.deepcopy(scene);bad['beats'][1]['dialogue'][0][key]=value
            with self.assertRaises(ValueError): c.plan_scene(p,compiled,headers,bad,20,12,VOCAB,'0.9 s')
        bad=copy.deepcopy(scene);bad['member_choices']['jay']=[2]
        with self.assertRaisesRegex(ValueError,'member choice'): c.plan_scene(p,compiled,headers,bad,20,12,VOCAB,'0.9 s')
    def test_native_cap_and_silence(self):
        p,cat,headers,scene,settings=fixture();compiled=b.compile_reference_preview(p,cat,headers)
        self.assertTrue(all(f/24<=12 for _,f in c.native_timing(VOCAB,'0.9 s',12)[2]))
        p['brief']='ฉากเงียบ ไม่มีบทพูด 20 วิ'
        with self.assertRaisesRegex(ValueError,'silence'): c.plan_scene(p,compiled,headers,scene,20,12,VOCAB,'0.9 s')
        with self.assertRaisesRegex(ValueError,'valid JSON'): c.parse_response('not json')
        with self.assertRaisesRegex(ValueError,'truncated'):c.write_scene(p,cat,headers,VOCAB,settings,complete=lambda _: {'choices':[{'finish_reason':'length','message':{'content':'{}'}}]})
