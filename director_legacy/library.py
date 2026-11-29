"""Persistent, additive custom catalog. Does not alter upstream files."""
import functools, json, re, sys, hashlib, math
from pathlib import Path
from .catalog import DIALS

DIAL_PATHS={k:f'dials/{v}.json' for k,v in DIALS.items() if k!='fetish'}

def validate_item(raw):
    if not isinstance(raw,dict):raise ValueError('Expected object')
    kind=raw.get('kind'); ident=str(raw.get('id','')); label=str(raw.get('label','')).strip()
    if kind not in ('preset','script','combo') or not re.fullmatch(r'spth_[A-Za-z0-9_-]{1,100}',ident) or not label or len(label)>200:raise ValueError('Invalid custom item ID or label')
    out=dict(kind=kind,id=ident,label=label,group=str(raw.get('group') or 'Companion Custom')[:120],cast=str(raw.get('cast') or 'any'),favorite=bool(raw.get('favorite')),origin=str(raw.get('origin',''))[:200])
    if out['cast'] not in ('any','m','mm','f','ff','mf'):raise ValueError('Invalid cast')
    if kind=='combo':
        v=raw.get('values',{}); keys=set(DIALS)|{'motion','energy','expression','life','talk_mode','sound_mode','pov','expr_read','fx_timing','dial_modes'}
        if not isinstance(v,dict) or any(k not in keys or (k!='dial_modes' and (not isinstance(x,str) or len(x)>2000)) for k,x in v.items()):raise ValueError('Invalid combo values')
        if 'dial_modes' in v and (not isinstance(v['dial_modes'],dict) or any(k not in DIALS or not isinstance(x,str) or len(x)>100 for k,x in v['dial_modes'].items())):raise ValueError('Invalid dial modes')
        out['values']=v
    elif kind=='script':
        script=raw.get('script');
        if not isinstance(script,str) or not script.strip() or len(script)>50000:raise ValueError('Enter script (up to 50000 characters)')
        out['script']=script
    else:
        category=raw.get('category');rule=raw.get('rule');
        if category not in DIAL_PATHS or not isinstance(rule,str) or not rule.strip() or len(rule)>15000:raise ValueError('Select supported dial and enter rule')
        out.update(category=category,rule=rule,domain=str(raw.get('domain') or 'general')[:100],aspect_best=raw.get('aspect_best') if raw.get('aspect_best') in ('9:16','16:9','either') else 'either',duration_best=str(raw.get('duration_best') or '')[:100])
    if kind=='preset' and 'pose3d' in raw:
        if category!='pose':raise ValueError('Pose rig must belong to Pose')
        rig=raw['pose3d']; joints={'pelvis','spine','neck','l_shoulder','l_elbow','l_wrist','r_shoulder','r_elbow','r_wrist','l_hip','l_knee','l_ankle','r_hip','r_knee','r_ankle'}
        if not isinstance(rig,dict) or set(rig)-joints:raise ValueError('Invalid pose joints')
        for name,angles in rig.items():
            if not isinstance(angles,list) or len(angles)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>180 for x in angles):raise ValueError('Invalid joint rotation')
        out['pose3d']=rig
    return out

def merge_catalog(base,items):
    # Use one persistent custom_library store; revision-specific keys avoid stale translations on rule edits.
    rows=list(base.get('entries',[])); index={(e['category'],e['id']):e for e in rows}
    for item in items.values():
        try:r=validate_item(item)
        except (ValueError,TypeError):continue
        if r['kind']!='preset':continue
        e=dict(category=r['category'],id=r['id'],label=r['label'],group=r['group'],rule=r['rule'],aspect=r['aspect_best'],aspect_tip='',duration=r['duration_best'],duration_tip='',multi_hop=False,domain=r['domain'])
        if (e['category'],e['id']) in index:continue
        e['key']=hashlib.sha256(json.dumps(e,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24];e['custom']=True;e['cast']=r['cast'];rows.append(e);index[e['category'],e['id']]=e
    for item in items.values():
        try:r=validate_item(item)
        except (ValueError,TypeError):continue
        if r['kind']!='combo' or ('combo',r['id']) in index:continue
        vals=r['values']; lines=[]
        for k,v in vals.items():
            if k=='dial_modes':continue
            names=[index.get((k,x),{}).get('label',x) for x in v.split(',')]
            lines.append(k+': '+', '.join(names))
        e=dict(category='combo',id=r['id'],label=r['label'],group=r['group'],rule='\n'.join(lines),aspect='',aspect_tip='',duration='',duration_tip='',multi_hop=False,values=vals)
        e['key']=hashlib.sha256(json.dumps(e,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24];e['custom']=True;e['cast']=r['cast'];rows.append(e)
    return {**base,'entries':rows}

def install(load):
    statuses=[]
    for name,m in list(sys.modules.items()):
        if not name.endswith('htc_sandtie.catalogs') or not callable(getattr(m,'_load_json',None)):continue
        orig=m._load_json
        if not getattr(orig,'_spth35',False):
            def wrap(original):
                @functools.wraps(original)
                def patched(rel,*a,**kw):
                    data=original(rel,*a,**kw)
                    if not isinstance(data,dict):return data
                    rows=load().values(); kind='scripts' if rel=='scripts.json' else 'options' if rel in DIAL_PATHS.values() else None
                    if not kind:return data
                    extra=[]
                    for r in rows:
                        if not isinstance(r,dict):continue
                        if kind=='scripts' and r.get('kind')=='script':extra.append({k:r[k] for k in ('id','label','group','script')})
                        elif kind=='options' and r.get('kind')=='preset' and DIAL_PATHS.get(r.get('category'))==rel:extra.append({k:r[k] for k in ('id','label','group','rule','domain','aspect_best','duration_best')})
                    old=data.get(kind,[]); ids={x.get('id') for x in old if isinstance(x,dict)}
                    return {**data,kind:[*old,*(x for x in extra if x['id'] not in ids)]}
                patched._spth35=True;return patched
            m._load_json=wrap(orig)
            if callable(getattr(m,'clear_cache',None)):m.clear_cache()
        statuses.append(name)
    return statuses

def invalidate():
    for name,m in list(sys.modules.items()):
        if name.endswith('htc_sandtie.catalogs') and callable(getattr(m,'clear_cache',None)):m.clear_cache()

def scripts_from_roots(roots):
    out={}
    for root in roots:
        for p in Path(root).glob('*/htc_sandtie/data/scripts.json'):
            try:
                for r in json.loads(p.read_text(encoding='utf-8-sig')).get('scripts',[]):
                    if isinstance(r,dict) and r.get('id') and isinstance(r.get('script'),str):out.setdefault(r['id'],{**{k:r.get(k,'') for k in ('id','label','group','script')},'kind':'script','builtin':True})
            except (OSError,ValueError,TypeError):continue
    return list(out.values())
