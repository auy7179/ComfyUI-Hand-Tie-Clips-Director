"""Director profile extension: scoped writer facts, Thai language and read-only audit."""
import contextvars, functools, re, sys
ROLES={'auto':'auto','identity':'identity','wardrobe':'wardrobe','bodyshape':'bodyshape','background':'background','product':'helper','prop':'helper','pose_motion':'pose_motion','style':'style','helper':'helper','generic':'generic'}
ALIASES={'location':'background','character':'identity','place':'background','subject':'identity'}
LANGS=('Auto','Thai','English','Japanese','Korean','Mandarin','French','Spanish','Russian','Portuguese','Italian')
PERSON={'identity','auto'}
NONPERSON={'wardrobe','bodyshape','background','product','prop','pose_motion','style','helper'}
THAI=re.compile(r'[\u0e01-\u0e5b]')
CTX=contextvars.ContextVar('director_asset_context',default=None)
def role_of(m):
    r=m.get('asset_type') or m.get('role') or 'auto';return ALIASES.get(r,r) if ALIASES.get(r,r) in ROLES else 'auto'
def clean(d,old):
    r=role_of(d); out=dict(old);out['asset_type']=r;out['native_role']=ROLES[r]
    for k,limit in [('asset_name',120),('profile_notes',2500),('pronouns',40),('accent',100),('voice_file',400),('age',10)]:
        v=d.get(k,'');
        if not isinstance(v,str) or len(v)>limit:raise ValueError('Invalid '+k)
        out[k]=v.strip()
    lang=d.get('language','Auto');policy=d.get('dialogue_policy','preserve');voice=d.get('voice_mode','timbre')
    if lang not in LANGS or policy not in ('preserve','adapt','free') or voice not in ('timbre','exact','none'):raise ValueError('Invalid profile option')
    out.update(language=lang,dialogue_policy=policy,voice_mode=voice,profile_version=1)
    if r not in PERSON:
        for k in ('pronouns','accent','voice_file','age'):out[k]=''
        out.update(language='Auto',dialogue_policy='preserve',voice_mode='none')
    return out

def key(source,file):
    f=str(file or '').strip().replace('\\','/')
    if source=='refmod' and f.lower().endswith('.safetensors'):f=f[:-12]
    return ('refmod:' if source=='refmod' else 'image:')+f

def profile(p,reg):return reg.get(key(p.get('source'),p.get('file')), {})
def facts(lab,reg):
    out=[]; warnings=[]; langs=set()
    pics=lab.get('pictures') or [];audios=lab.get('audios') or []
    tags={str(p.get('tag','')).lower().lstrip('@'):p for p in pics if p.get('subject') is not None and role_of(profile(p,reg)) in PERSON}
    scope={'wardrobe':'Only clothing, fit, materials and accessories; never copy face or body identity.', 'bodyshape':'Only body proportions; preserve the character face and wardrobe.', 'background':'Scene environment and layout only; no person identity.', 'product':'Product geometry, packaging and label only; do not turn it into a person.', 'prop':'Object appearance and scale only.', 'helper':'Object/reference details only.', 'pose_motion':'Only pose or movement; preserve cast and outfit.', 'style':'Only visual treatment, lighting and palette; preserve cast and scene geometry.'}
    for p in pics:
        m=profile(p,reg)
        if not m or not m.get('profile_version'):continue
        r=role_of(m);label=p.get('label','');sn=p.get('subject');line=f'{label} (@{p.get("tag", "")}) asset type {r}.'
        if m.get('asset_name'):line+=' Name: '+m['asset_name']+'.'
        if r in scope:line+=' '+scope[r]
        if r in {'background','style','product','prop','helper'} and sn is not None:warnings.append(f'{label}: {r} is assigned to Subject {sn}; review Refs binding.')
        owner=str(m.get('owner') or '').lower().lstrip('@')
        if owner and r in NONPERSON:
            target=tags.get(owner)
            if target:line+=f' Apply to <Subject {target["subject"]}> as appropriate; not a new cast member.'
            else:warnings.append(f'{label}: owner @{owner} is not an active character tag.')
        if r in PERSON:
            if sn is not None:line+=f' Character <Subject {sn}>.'
            if m.get('lock',True):
                for k in ('gender','pronouns','age'):
                    v=m.get(k)
                    if v and v not in ('unspecified','auto'):line+=f' Preserve {k}: {v}.'
            if m.get('language','Auto')!='Auto':langs.add(m['language']);line+=' Spoken language: '+m['language']+'.'
            if m.get('accent'):line+=' Accent: '+m['accent']+'.'
            if m.get('dialogue_policy')=='preserve':line+=' Preserve user-provided dialogue verbatim; do not invent speech when silent.'
            if m.get('voice_file') and m.get('voice_mode')!='none':
                vf=m['voice_file'].replace('\\','/'); matches=[a for a in audios if str(a.get('file','')).replace('\\','/')==vf and (a.get('subject') is None or a.get('subject')==sn)]
                if len(matches)==1:line+=f' Use {matches[0]["label"]} for this character as '+('exact audio signal' if m['voice_mode']=='exact' else 'voice timbre')+'.'
                else:warnings.append(f'{label}: voice file not uniquely resolved in active Audio labels; do not invent audio index.')
        if m.get('profile_notes'):line+=' Asset details: '+m['profile_notes']
        out.append(line)
    return out,warnings,langs

def install(registry):
    status=[]
    for name,m in list(sys.modules.items()):
        if not name.endswith('.htc_sandtie.writer'):continue
        prefix=name.rsplit('.',1)[0]; dlg=sys.modules.get(prefix+'.dialogue');refs=sys.modules.get(prefix+'.refs')
        if not dlg or not refs or not all(callable(getattr(m,k,None)) for k in ('run_sandtie_write','build_flavor_facts')) or not all(callable(getattr(refs,k,None)) for k in ('sandtie_labels','is_likely_person_ref','load_ref_bank')) or not callable(getattr(dlg,'detect_target_language',None)):
            status.append({'module':name,'ready':False,'feature':'asset_profiles','reason':'Unsupported upstream API'});continue
        if not getattr(m,'_director_asset17',False):
            old_run=m.run_sandtie_write;old_facts=m.build_flavor_facts;old_labels=refs.sandtie_labels;old_detect=dlg.detect_target_language;old_person=refs.is_likely_person_ref;old_bank=refs.load_ref_bank
            def bind_run(orig):
                @functools.wraps(orig)
                async def run(*a,**kw):
                    state={'langs':set(),'warnings':[],'preserve':False};token=CTX.set(state)
                    try:
                        result=await orig(*a,**kw)
                        if isinstance(result,dict):
                            block=result.get('block','')
                            if isinstance(block,str) and block:
                                brief=str(kw.get('brief',a[1] if len(a)>1 else '') or '')
                                if state['preserve']:
                                    expected=re.findall(r'<d>\s*(?:\[[^\]]*\]\s*)?(.*?)</d>',brief,re.S|re.I)
                                    if not expected and re.search(r'พูด|กล่าว|ถาม|ตอบ|\b(?:says?|speaks?|asks?|dialogue)\b',brief,re.I):
                                        expected=[x or y for x,y in re.findall(r'"([^"\n]+)"|“([^”\n]+)”',brief)]
                                    actual=re.findall(r'<d>\s*(?:\[[^\]]*\]\s*)?(.*?)</d>',block,re.S|re.I)
                                    for q in expected:
                                        if q.strip() not in [v.strip() for v in actual]:state['warnings'].append('Supplied dialogue missing or changed; review original line: '+q[:200])
                                for tag,text in re.findall(r'<d>\s*\[([^\]]+)\]\s*(.*?)</d>',block,re.S|re.I):
                                    if THAI.search(text) and not tag.lower().startswith('thai'):state['warnings'].append('Thai dialogue has non-Thai language tag; review before render.')
                            if state['warnings']:result['warnings']=list(dict.fromkeys([*(result.get('warnings') or []),*state['warnings']]))
                        return result
                    finally:CTX.reset(token)
                return run
            def bind_labels(orig):
                @functools.wraps(orig)
                def labels(*a,**kw):
                    lab=orig(*a,**kw);state=CTX.get()
                    if state is not None:
                        _,warn,langs=facts(lab,registry());state['langs']=langs;state['warnings'].extend(warn);state['preserve']=any(profile(p,registry()).get('dialogue_policy')=='preserve' and role_of(profile(p,registry())) in PERSON for p in lab.get('pictures',[]))
                    return lab
                return labels
            def bind_facts(orig):
                @functools.wraps(orig)
                def enriched(*a,**kw):
                    rows,cam=orig(*a,**kw);extra,warn,_=facts(kw.get('lab') or {},registry());state=CTX.get()
                    if state is not None:state['warnings'].extend(warn)
                    return rows+(['DIRECTOR ASSET PROFILES (active resolved references only):',*extra] if extra else []),cam
                return enriched
            def bind_detect(orig):
                @functools.wraps(orig)
                def detect(brief='',acc_opt=None):
                    explicit=str((acc_opt or {}).get('lang') or '').strip();base=orig(brief,acc_opt)
                    if explicit and explicit.lower() not in ('auto','english'):return base
                    text=str(brief or '')
                    if re.search(r'\b(?:in|speaks?)\s+thai\b|\bthai\s+(?:dialogue|speech|voice)\b|พูดภาษาไทย|\[Thai\]',text,re.I):return 'Thai'
                    if re.search(r'\b(?:in|speaks?)\s+english\b|\benglish\s+(?:dialogue|speech|voice)\b|พูดภาษาอังกฤษ',text,re.I):return 'English'
                    if THAI.search(text) and base=='English':return 'Thai'
                    st=CTX.get();langs=st['langs'] if st is not None else set()
                    return next(iter(langs)) if len(langs)==1 and base=='English' else base
                return detect
            def bind_person(orig):
                @functools.wraps(orig)
                def person(p,*a,**kw):
                    meta=profile(p,registry());r=role_of(meta)
                    if meta.get('profile_version') and r in NONPERSON:return False
                    return orig(p,*a,**kw)
                return person
            def bind_bank(orig):
                @functools.wraps(orig)
                def bank(*a,**kw):
                    rows=orig(*a,**kw);reg=registry()
                    return [{**r,'director_asset_type':role_of(profile(r,reg)), 'director_profile':True} if profile(r,reg).get('profile_version') else r for r in rows] if isinstance(rows,list) else rows
                return bank
            refs.load_ref_bank=bind_bank(old_bank)
            new_run=bind_run(old_run);m.run_sandtie_write=new_run;m.build_flavor_facts=bind_facts(old_facts);refs.sandtie_labels=bind_labels(old_labels);dlg.detect_target_language=bind_detect(old_detect);refs.is_likely_person_ref=bind_person(old_person)
            if getattr(refs,'personal_labels',None) is old_labels:refs.personal_labels=refs.sandtie_labels
            for n,mod in list(sys.modules.items()):
                if n.startswith(prefix+'.') and getattr(mod,'run_sandtie_write',None) is old_run:mod.run_sandtie_write=new_run
            if isinstance(getattr(dlg,'_NATIVE_LANG_SCRIPT_RX',None),dict):dlg._NATIVE_LANG_SCRIPT_RX['Thai']=THAI
            m._director_asset17=True
        status.append({'module':name,'ready':True,'feature':'asset_profiles'})
    return status
