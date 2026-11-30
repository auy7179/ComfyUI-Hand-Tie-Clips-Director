import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import director_recommend as d

count=0
def check(ok):
    global count
    assert ok
    count+=1

def row(scope, cat, kind='preset', keys=(), mode='sequence', subjects=(), text='', value=''):
    return dict(scope=scope,category=cat,kind=kind,keys=list(keys),mode=mode,subjects=list(subjects),text=text,value=value,reason='Fits scene')

pool={'cam5':'camera','cam1':'camera','cam4':'camera','blue':'light','coat':'wardrobe','shirt':'wardrobe'}
rows=[row('global','camera',keys=['cam5','cam1','cam4']),row('global','light',keys=['blue']),row('2','wardrobe',keys=['coat','shirt'],mode='split',subjects=['jay','nont']),row('3','fix:motion','fix',value='Freeze')]
reply={'summary':'Direction','directions':rows}
check(d.validate(reply,pool,['global','1','2','3'],['jay','nont'],full=True)['directions'][0]['keys']==['cam5','cam1','cam4'])
for invalid in [row('9','camera',keys=['cam5']),row('global','camera',keys=['blue']),row('global','camera',keys=['unknown']),row('2','wardrobe',keys=['coat'],mode='split',subjects=['ghost']),row('2','wardrobe',keys=['coat','shirt'],mode='split',subjects=['jay','jay']),row('1','fix:motion','fix',value='Impossible'),row('global','light','inherit'),row('1','light','custom',text='')]:
    try:
        d.validate({'summary':'Bad','directions':[invalid]},pool,['global','1','2','3'],['jay','nont'])
    except ValueError:
        check(True)
    else:
        raise AssertionError(invalid)
check(d.validate({'summary':'Auto','directions':[row('global','camera','auto'),row('global','light','custom',text='Cool blue key')]},pool,['global'],[],full=True)['directions'][0]['kind']=='auto')

async def main():
    payload={'scope':'global','all':True,'full':True,'subjects':['jay','nont'],'candidates':[{'key':k,'category':v} for k,v in pool.items()]}
    calls=[]
    async def complete(messages,schema):
        calls.append((messages,schema))
        return '30 seconds, 3 hops' if len(calls)==1 else json.dumps(reply)
    out=await d.recommend('horror',complete_fn=complete,payload=payload,thread=[],hops=3)
    check(out['ok'] and out['attempts']==2 and len(out['director_directions'])==3 and any(x['category']=='wardrobe' for x in out['director_omitted']))
    props=calls[0][1]["properties"]["directions"]["items"]["properties"]
    check("fix:motion" in props["category"]["enum"] and "performance" not in props["category"]["enum"] and "Previous output rejected" in calls[1][0][-1]["content"])
    check(props["scope"]["enum"]==["global","1","2","3"] and "enum" not in props["text"] and "enum" not in props["reason"])
    check(set(props["keys"]["items"]["enum"])==set(pool)-{"coat","shirt"})
    check("wardrobe" not in props["category"]["enum"] and "fix:steering" not in props["category"]["enum"])
    async def bad(messages,schema): return 'not JSON'
    out=await d.recommend('horror',complete_fn=bad,payload=payload,thread=[],hops=3)
    check(not out['ok'] and out['attempts']==2 and 'director_directions' not in out)
    async def route(messages,schema):
        check(schema==d.ROUTE_SCHEMA)
        return json.dumps({'summary':'multi-hop','route':'write'})
    out=await d.recommend('horror',complete_fn=route,payload={'scope':'global'},thread=[],hops=3,route=True)
    check(out['ok'] and out['director_route']=='write')
    # Regression fixture based on the reported Qwen shape, using synthetic
    # candidate keys (the user's exact shortlist was not supplied).
    payload["candidates"] += [{"key":"hash_dolly","id":"dolly_push_to_ecu_eyes","category":"camera"}]
    mixed = [row('global','performance','fix',keys=['fix:motion'],value='slow'),
             row('1','camera',keys=['dolly_push_to_ecu_eyes']),
             row('global','lighting','preset',keys=['blue'])]
    async def mixed_reply(messages,schema):
        return json.dumps({'summary':'30s 🎬','directions':mixed},ensure_ascii=False)
    out=await d.recommend('horror',complete_fn=mixed_reply,payload=payload,thread=[],hops=3)
    check(out['ok'] and not out['director_partial'] and out['attempts']==1)
    by_cat={r['category']:r for r in out['director_directions']}
    check(by_cat['fix:motion']['keys']==[] and by_cat['fix:motion']['value']=='Slow')
    check(by_cat['camera']['keys']==['hash_dolly'] and by_cat['light']['keys']==['blue'])
    check(len(out['director_trace'][0]['normalized'])>=3 and '🎬' in out['director_trace'][0]['raw'])
    calls=[]
    async def repair(messages,schema):
        calls.append(messages)
        return json.dumps({'summary':'horror','directions':[row('1','camera',keys=['cam5']),row('1','light',keys=['not_known'])] if len(calls)==1 else [row('1','camera',keys=['cam5']),row('1','light',keys=['blue'])]})
    out=await d.recommend('horror',complete_fn=repair,payload=payload,thread=[],hops=3)
    check(out['ok'] and not out['director_partial'] and out['attempts']==2 and len(out['director_directions'])==2)
    check('not_known' in calls[1][-1]['content'] and 'cam5' in calls[1][-1]['content'])
    async def partial(messages,schema):
        return json.dumps({'summary':'horror','directions':[row('1','camera',keys=['cam5']),row('1','light',keys=['not_known'])]})
    out=await d.recommend('horror',complete_fn=partial,payload=payload,thread=[],hops=3)
    check(out['ok'] and out['director_partial'] and len(out['director_directions'])==1 and out['warnings'])
    check(out['director_directions'][0]['keys']==['cam5'])
    try:
        d.normalize_row(row('1','camera',keys=['dolly_push_to_ecu_eyes']),{'hash_dolly':'camera','other':'camera'},[{'key':'hash_dolly','id':'dolly_push_to_ecu_eyes','category':'camera'},{'key':'other','id':'dolly_push_to_ecu_eyes','category':'camera'}])
    except ValueError:
        check(True)
    else:
        raise AssertionError('ambiguous ID accepted')
    try:
        d.normalize_row(row('1','camera',keys=['blue']),pool,[{'key':'cam5','id':'blue','category':'camera'}])
    except ValueError:
        check(True)
    else:
        raise AssertionError('wrong-category exact key reinterpreted')
    noisy = [row('global','camera',keys=['cam5']),row('global','light',keys=['blue']),
             row('global','wardrobe','custom',text='Change coat'),row('global','character','custom',text='Different face'),
             row('global','accent','custom',text='Farsi'),row('global','fix:steering','fix',value='All 50'),
             row('global','place','custom',text='New location'),row('global','fix:talk_mode','fix',value='All')]
    async def noisy_reply(messages,schema):
        check("reference_inventory" in messages[-1]["content"])
        return json.dumps({'summary':'horror','directions':noisy})
    payload['policy']={'categories':['wardrobe','accent','fix:steering'],'inventory':[{'tag':'jay','gender':'male','language':'Thai','type':'identity'}]}
    out=await d.recommend('horror',complete_fn=noisy_reply,payload=payload,thread=[],hops=3)
    check(out['ok'] and out['attempts']==1 and len(out['director_directions'])==2)
    check(len(out['director_omitted'])==6 and not out['director_partial'])
    many = [row('global','fix:'+k,'fix',value=v[0]) for k,v in d.FIX.items() if 'fix:'+k in d.AUTO_BASE]
    many += [row('global','camera',keys=['cam5']),row('global','light',keys=['blue']),row('global','style','custom',text='Noir')]
    async def many_reply(messages,schema): return json.dumps({'summary':'too many','directions':many})
    out=await d.recommend('horror',complete_fn=many_reply,payload=payload,thread=[],hops=3)
    check(len(out['director_directions'])==7 and {r['category'] for r in out['director_directions']} >= {'camera','light'})
    check(any('budget' in r['reason'] for r in out['director_omitted']))
asyncio.run(main())
print('PASS',count,'backend assertions')
