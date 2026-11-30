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
    check(out['ok'] and out['attempts']==2 and len(out['director_directions'])==4)
    check(calls[0][1]==d.SCHEMA and 'Previous output rejected' in calls[1][0][-1]['content'])
    async def bad(messages,schema): return 'not JSON'
    out=await d.recommend('horror',complete_fn=bad,payload=payload,thread=[],hops=3)
    check(not out['ok'] and out['attempts']==2 and 'director_directions' not in out)
    async def route(messages,schema):
        check(schema==d.ROUTE_SCHEMA)
        return json.dumps({'summary':'multi-hop','route':'write'})
    out=await d.recommend('horror',complete_fn=route,payload={'scope':'global'},thread=[],hops=3,route=True)
    check(out['ok'] and out['director_route']=='write')
asyncio.run(main())
print('PASS',count,'backend assertions')
