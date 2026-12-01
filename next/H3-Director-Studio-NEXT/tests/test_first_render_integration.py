"""Synthetic regression fixtures for the independent NEXT integration boundary."""
import copy
import importlib
import json
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
f, b, c, n = [importlib.import_module(ROOT.name+'.'+x) for x in ('foundation','bridge','creative','native_trial')]
VOCAB={'fps':24,'durations':{str(k)+' s':v for k,v in b.FRAME_TABLE.items()},'overlaps':b.OVERLAPS}

def fixture():
    p=f.new_production('film-trial','film')
    p['brief']='@alpha ถามว่า "สบายดีไหม"\n@beta ตอบว่า "สบายดีครับ"\n20 วิ ฮอปละไม่เกิน 12 วิ'
    catalog=[{'asset_id':'asset-'+t,'label':t.title(),'source':'refmod','file':t,'tag':t,'role':'identity','description':'Adult actor','voice_hint':t+'.wav','voice_bible':t+'.wav','voice_profile':t+'.wav'} for t in ('alpha','beta')]
    p['refs']=[{'id':a['tag'],'asset_id':a['asset_id'],'label':a['label'],'asset':a,'members':[0,2,3],'member_header_checked':True} for a in catalog]
    headers={a['tag']:{'ok':True,'kind':'bundle','members':[{'index':i,'kind':'image'} for i in (0,2,3)],'voice':{'file':a['voice_bible']}} for a in catalog}
    beats=[]
    for seconds,action,dialogue,refs in [(3,'@alpha watches @beta.',[],['alpha','beta']),(3,'@beta nods.',[],['beta']),(4,'@alpha speaks.',[{'speaker':'@ALPHA','text':'สบายดีไหม'}],['alpha']),(4,'@beta responds.',[{'speaker':'@beta','text':'สบายดีครับ'}],['beta']),(3,'@alpha and @beta smile.',[],['alpha','beta'])]:
        beats.append({'seconds':seconds,'action':action,'camera':'Natural framing','sound':'Room tone','dialogue':dialogue,'refs':refs})
    scene={'title':'Meeting','synopsis':'Two people meet.','emotional_arc':'Warm','beats':beats,'member_choices':{'@ALPHA':[0,3],'beta':[0,2]}}
    settings={'model':'fixture','total':20,'max_hop':12,'overlap':'0.9 s','talk':60}
    return p,catalog,headers,scene,settings

def completion(scene):
    return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(scene,ensure_ascii=False)}}]}

class FirstRenderIntegrationTest(unittest.TestCase):
    def test_replay_aliases_and_duration(self):
        p,cat,headers,scene,settings=fixture();before=copy.deepcopy(p)
        result=c.write_scene(p,cat,headers,VOCAB,{**settings,'replay':json.dumps(scene,ensure_ascii=False)},complete=lambda _:self.fail('Replay called LLM'))
        self.assertEqual(p,before);self.assertTrue(result['writer_diagnostics']['replay']);self.assertEqual(result['writer_diagnostics']['written_seconds'],17)
        self.assertAlmostEqual(result['timing']['seconds'],20,delta=1);self.assertFalse(result['queue_allowed']);self.assertFalse(result['blockers'])
        self.assertEqual(result['ref_plan']['refs'][0]['members'],[0,3]);self.assertEqual(result['ref_plan']['refs'][1]['members'],[0,2])
        self.assertTrue(any('@alpha (S1) says <d>[Thai] สบายดีไหม</d>' in s['beat'] for s in result['shot_plan']['shots']))
    def test_auto_and_bounded_repair(self):
        p,cat,headers,scene,settings=fixture();p['brief']='@alpha และ @beta คุยกัน 20 วิ'
        bad=copy.deepcopy(scene);bad['beats'][2]['dialogue'][0]['speaker']='unknown';calls=[]
        def call(body):
            calls.append(body);ctx=json.loads(body['messages'][1]['content']);ctx=ctx.get('original_context',ctx)
            self.assertEqual(ctx['dialogue_policy']['target_turns'],6);self.assertEqual(ctx['dialogue_policy']['allowed_speakers'],['alpha','beta'])
            return completion(bad if len(calls)==1 else scene)
        result=c.write_scene(p,cat,headers,VOCAB,settings,complete=call);self.assertEqual(len(calls),2);self.assertEqual(result['writer_diagnostics']['repair_attempts'],1)
        with self.assertRaisesRegex(ValueError,'unknown or ambiguous'):c.write_scene(p,cat,headers,VOCAB,settings,complete=lambda _:completion(bad))
        with self.assertRaisesRegex(ValueError,'conflicts'):c.write_scene({**p,'brief':'@alpha พูด "สบายดีไหม"'},cat,headers,VOCAB,{**settings,'talk':0},complete=lambda _:self.fail('Conflicting policy called LLM'))
    def test_native_dry_evidence(self):
        p,cat,headers,scene,settings=fixture();result=c.write_scene(p,cat,headers,VOCAB,{**settings,'replay':json.dumps(scene,ensure_ascii=False)});p['draft']['creative']=result
        graph={'5':{'class_type':'HandTieClips','inputs':{**{k:[str(i),0] for i,k in enumerate(b.WIRES,1)},'overlap':'0.9 s','shot_plan':'','ref_plan':'',**n.TRIAL}},**{str(i):{'class_type':'Load','inputs':{}} for i in range(1,5)}}
        oi={'HandTieClips':{'input':{'required':{k:['STRING'] for k in (*b.WIRES,*b.PLAN_FIELDS,*n.TRIAL)}}}}
        fake=types.SimpleNamespace(_refs=types.SimpleNamespace(parse_ref_plan=json.loads),_plan=types.SimpleNamespace(parse_plan=lambda s:json.loads(s)['shots'],validate_shot_refs=lambda *x:None))
        trial=n.prepare_trial(p,graph,'5',oi,lambda _:fake);dry=trial['graph'];self.assertFalse(trial['queue_allowed']);self.assertEqual(graph['5']['inputs']['shot_plan'],'')
        chunks=[f'DRY RUN - {len(result["hops"])} hop(s) compiled, nothing rendered. test would deliver {result["timing"]["frames"]} frames ({result["timing"]["seconds"]:.1f}s) at 576x1024.'];logs=[];ids={'alpha':1,'beta':2}
        for h in result['hops']:
            i=h['hop'];ds=[d for j in h['beats'] for d in result['beats'][j-1]['dialogue']];speakers=sorted({d['speaker'] for d in ds})
            chunks.append(f'===== hop {i} prompt =====');chunks.extend(f'<Audio {k}> is the voice-timbre reference for <Subject {ids[t]}> (S{ids[t]}).' for k,t in enumerate(speakers,1));chunks.extend(f'<Subject {ids[d["speaker"]]}> (S{ids[d["speaker"]]}) says <d>[Thai] {d["text"]}</d>' for d in ds)
            payload=', '.join('@'+t for t in speakers)+f' attached ({len(speakers)} clip(s) as <Audio>)' if speakers else 'none attached';logs.append(f'[HandTieClips] hop {i}: voice ref {payload} (voice_every_hop=speaking)')
        info='\n'.join(chunks);log='\n'.join(logs)
        approved=n.approve_render(p,dry,'5',oi,info,log,lambda _:fake);self.assertEqual(approved['graph']['5']['inputs']['dry_run'],'off');self.assertFalse(approved['queue_allowed']);self.assertEqual(dry['5']['inputs']['dry_run'],'on')
        for bad_info,bad_log in [(info.replace('สบายดีไหม','ผิด'),log),(info,log+'\n'+logs[0]),(info.replace('would deliver '+str(result['timing']['frames']),'would deliver 1'),log)]:
            with self.assertRaises(ValueError):n.approve_render(p,dry,'5',oi,bad_info,bad_log,lambda _:fake)

if __name__=='__main__':unittest.main()
