"""Opt-in SandTie Writer adapter. No upstream disk edits; no render hooks."""
import contextvars, functools, inspect, json, re, sys
from pathlib import Path

PRONOUNS={'male':('his','him','he'),'female':('her','her','she'),'neutral':('their','them','they'),'unspecified':('their','them','they')}
ROLES={'auto','identity','bodyshape','wardrobe','prop','product','background','pose_motion','style'}
RET={'wardrobe':'partially_copy','prop':'prop','product':'prop','background':'reference','identity':'fully_preserved','bodyshape':'fully_preserved'}
DEFAULT={'writer_tokens':0,'thinking':'default','neutral_unknown':True}
ACTIVE=contextvars.ContextVar('spth_identity_request',default=None)

def key_for(source,file):
    name=str(file or '').strip().replace('\\','/')
    if source=='refmod': return 'refmod:'+name.removesuffix('.safetensors')
    return 'image:'+name

def clean_meta(data):
    role=data.get('role','auto'); gender=data.get('gender','unspecified'); owner=str(data.get('owner','')).strip().lstrip('@')
    if role not in ROLES or gender not in PRONOUNS: raise ValueError('Invalid role or gender')
    if owner and not re.fullmatch(r'[A-Za-z0-9_]{1,80}',owner): raise ValueError('Owner must be an @tag')
    nationality=str(data.get('nationality','')).strip()
    if len(nationality)>80 or (nationality and not re.fullmatch(r'[A-Za-z][A-Za-z -]*',nationality)): raise ValueError('Nationality: English letters, spaces and hyphens only')
    return dict(role=role,gender=gender,owner=owner,nationality=nationality,lock=bool(data.get('lock',True)))

def prefix(meta):
    g=meta.get('gender','unspecified'); n=meta.get('nationality','')
    word={'male':'male','female':'female','neutral':'person','unspecified':'person'}[g]
    return (n+' '+word if n else word.capitalize())+('. Pronouns: '+ {'male':'he/him/his','female':'she/her/hers','neutral':'they/them/their'}[g] if g!='unspecified' else '')

def description(desc,meta,subject=None):
    desc=str(desc or '').strip(); role=meta.get('role','auto'); g=meta.get('gender','unspecified')
    if subject is not None and meta.get('lock') and (g!='unspecified' or meta.get('nationality')):
        # Remove only our own previous prefix or an initial explicit gender phrase; leave other text intact.
        desc=re.sub(r'^(?:(?:[A-Za-z -]+ )?(?:male|female|person)\. Pronouns: (?:he/him/his|she/her/hers|they/them/their)\.\s*)','',desc,flags=re.I)
        p=prefix(meta)+'. '
        if not desc.startswith(p): desc=p+desc
    elif subject is None and role not in ('auto','identity','bodyshape'):
        owner=meta.get('owner',''); p=role.capitalize()+' reference'+(' for @'+owner if owner else '')+'. '
        if not desc.startswith(p): desc=p+desc
    return desc.strip()

def adapt_plan(raw, registry, fallback_desc=None):
    try: data=json.loads(raw) if isinstance(raw,str) and raw.strip() else raw
    except (ValueError,TypeError): return raw,{},[]
    rows=data if isinstance(data,list) else data.get('refs',[]) if isinstance(data,dict) else []
    if not isinstance(rows,list): return raw,{},[]
    locks={}; conflicts=set(); notes=[]; tags={str(r.get('tag','')).lstrip('@') for r in rows if isinstance(r,dict)}
    for r in rows:
        if not isinstance(r,dict) or not r.get('file'): continue
        m=registry.get(key_for(r.get('source'),r['file']))
        if not isinstance(m,dict): continue
        sn=r.get('subject'); g=m.get('gender','unspecified'); role=m.get('role','auto')
        if sn not in (None,'') and m.get('lock') and g!='unspecified':
            try: n=int(sn)
            except (TypeError,ValueError): continue
            if n in locks and locks[n]!=g: conflicts.add(n)
            locks[n]=g
        owner=m.get('owner','')
        if owner and owner not in tags:
            notes.append(f"@{r.get('tag')}: assigned @{owner} is not in this reference plan")
            m=dict(m,owner='')
        base=r.get('desc') or (fallback_desc or {}).get(str(r.get('tag','')).lstrip('@'),'')
        r['desc']=description(base,m,None if sn in (None,'') else sn)
        if sn in (None,'') and role in RET and role not in ('identity','bodyshape'): r['retention']=RET[role]
    if conflicts: raise ValueError('Conflicting locked genders for Subject(s): '+', '.join(map(str,sorted(conflicts))))
    return json.dumps(data,ensure_ascii=False) if isinstance(data,(list,dict)) else raw,locks,notes

def explicit_gender(text):
    t=str(text or '')
    # Our controlled prefix, or an explicit gender noun in source text, never wardrobe/style.
    m=re.match(r'^\s*(?:[A-Za-z -]+\s+)?(male|female|person)\.\s*Pronouns:',t,re.I)
    if m:return {'male':'male','female':'female','person':'neutral'}[m[1].lower()]
    a=bool(re.search(r'\b(?:male|man|boy|he|him|his)\b',t,re.I)); b=bool(re.search(r'\b(?:female|woman|girl|she|her|hers)\b',t,re.I))
    return 'male' if a and not b else 'female' if b and not a else None

def module_roots():
    for m in list(sys.modules.values()):
        f=getattr(m,'__file__',None)
        if not f:continue
        p=Path(f)
        if p.name=='writer.py' and p.parent.name=='htc_sandtie' and p.parent.parent.name.lower().startswith(('comfyui-hand-tie-clips','comfyui-sandtie-promptrig')):
            yield m

def install(settings_get, registry_get):
    status=[]
    for wr in module_roots():
        name=wr.__name__; root=name.rsplit('.',2)[0]; llm=sys.modules.get(root+'.llm'); refs=getattr(wr,'_refs',None); st=getattr(wr,'_st',None)
        fn=getattr(wr,'run_sandtie_write',None)
        if not inspect.iscoroutinefunction(fn) or not {'complete_fn','ref_plan','flavors'}<=set(inspect.signature(fn).parameters):
            status.append({'pack':name,'ready':False,'reason':'writer signature changed'});continue
        if getattr(fn,'_spth34',False): status.append({'pack':name,'ready':True,'thinking':bool(getattr(getattr(llm,'_chat_body',None),'_spth34',False))});continue
        def wrap_writer(original, refs_module):
            @functools.wraps(original)
            async def wrapped(*args,**kw):
                settings=dict(settings_get()); reg=registry_get(); raw=kw.get('ref_plan',''); fallback={}
                if reg and raw and refs_module and callable(getattr(refs_module,'sandtie_labels',None)):
                    try:
                        lab=refs_module.sandtie_labels(raw,voice_files=kw.get('voice_files',()))
                        fallback={str(p.get('tag','')).lstrip('@'):p.get('raw_desc') or p.get('desc') or '' for p in lab.get('pictures',[])}
                    except Exception: pass
                cooked,locks,notes=adapt_plan(raw,reg,fallback)
                if reg: kw['ref_plan']=cooked
                complete=kw.get('complete_fn'); used=[]
                if complete:
                    async def boosted(*a,**k):
                        cap=int(settings.get('writer_tokens',0)); old=k.get('max_tokens');
                        # Keep tiny vision/caption calls at upstream budget.
                        if old is None or int(old)>=1000:
                            if cap: k['max_tokens']=cap; used.append(cap)
                            if locks and a and isinstance(a[0],list):
                                msgs=[dict(m) if isinstance(m,dict) else m for m in a[0]]
                                rule='\nUser-specified character identity (authoritative throughout all sections; use exact subject numbers): '+ '; '.join(f'<Subject {n}>: '+{'male':'male, he/him/his','female':'female, she/her/hers','neutral':'they/them/their'}[g] for n,g in sorted(locks.items()))+'. Preserve dialogue, staging, camera and reference labels.'
                                if msgs and isinstance(msgs[0],dict) and msgs[0].get('role')=='system' and isinstance(msgs[0].get('content'),str):
                                    msgs[0]['content']+=rule; a=(msgs,*a[1:])
                            return await complete(*a,**k)
                        # Vision/caption requests retain native thinking flags and budget.
                        t=ACTIVE.set((dict(settings,thinking='default'),locks))
                        try:return await complete(*a,**k)
                        finally:ACTIVE.reset(t)
                    kw['complete_fn']=boosted
                token=ACTIVE.set((settings,locks))
                try: out=await original(*args,**kw)
                finally: ACTIVE.reset(token)
                if isinstance(out,dict):
                    if used: notes.append(f'Companion Writer max_tokens={used[-1]} (reasoning + answer)')
                    if locks:
                        notes.append('Companion identity metadata: '+', '.join(f'S{n}={g}' for n,g in sorted(locks.items())))
                        block=str(out.get('block') or '')
                        defs=re.search(r'(?is)subject_definitions:\s*(.*?)(?:\n\s*summary:|$)',block)
                        if defs:
                            for n,g in locks.items():
                                m=re.search(rf'(?i)<Subject\s+{n}>\s*([^\n<]*)',defs[1])
                                if m and ((g=='male' and re.search(r'\b(?:woman|female|girl)\b',m[1],re.I)) or (g=='female' and re.search(r'\b(?:man|male|boy)\b',m[1],re.I))):
                                    notes.append(f'Companion: review Subject {n} identity in subject_definitions; possible conflicting gender. No automatic rewrite.')
                    if notes: out['warnings']=list(out.get('warnings') or [])+notes
                return out
            wrapped._spth34=True;return wrapped
        wr.run_sandtie_write=wrap_writer(fn,refs)
        def wrap_eth(original):
            @functools.wraps(original)
            def wrapped(text,brief='',*a,**k):
                ctx=ACTIVE.get()
                if not ctx:return original(text,brief,*a,**k)
                g=explicit_gender(text); result=original(text,brief,*a,**k)
                if g and result:
                    # Only repair the ethnicity phrase, not dialogue or action prose.
                    target={'male':'male','female':'female','neutral':'person'}[g]
                    result=re.sub(r'\b(?:woman|man|girl|boy|male|female|person)\b',target,result,count=1,flags=re.I) if re.search(r'\b(?:woman|man|girl|boy|male|female|person)\b',result,re.I) else result+' '+target
                elif g and not result: result={'male':'male','female':'female','neutral':'person'}[g]
                elif ctx[0].get('neutral_unknown') and result and not explicit_gender(text):
                    result=re.sub(r'\b(?:woman|man|girl|boy|male|female)\b','person',result,count=1,flags=re.I)
                return result
            wrapped._spth34=True;return wrapped
        if refs and callable(getattr(refs,'extract_ethnicity_phrase',None)):
            old=refs.extract_ethnicity_phrase
            if not getattr(old,'_spth34',False): refs.extract_ethnicity_phrase=wrap_eth(old)
        def wrap_pron(original):
            @functools.wraps(original)
            def wrapped(s_n,lab=None,brief='',flavors=None):
                ctx=ACTIVE.get()
                if ctx:
                    if s_n in ctx[1]:return PRONOUNS[ctx[1][s_n]]
                    if ctx[0].get('neutral_unknown'):
                        txt=' '.join(str(p.get('desc','')) for p in (lab or {}).get('pictures',[]) if p.get('subject')==s_n)
                        return PRONOUNS[explicit_gender(txt) or 'neutral']
                return original(s_n,lab=lab,brief=brief,flavors=flavors)
            wrapped._spth34=True;return wrapped
        if st and callable(getattr(st,'infer_subject_pronouns',None)):
            old=st.infer_subject_pronouns
            new=old if getattr(old,'_spth34',False) else wrap_pron(old);st.infer_subject_pronouns=new
            if getattr(wr,'_infer_subject_pronouns',None) is old:wr._infer_subject_pronouns=new
        def wrap_body(original):
            @functools.wraps(original)
            def wrapped(*a,**k):
                b=original(*a,**k);ctx=ACTIVE.get()
                if ctx and ctx[0].get('thinking') in ('on','off'):
                    enabled=ctx[0]['thinking']=='on'; b['enable_thinking']=enabled;b['chat_template_kwargs']={**b.get('chat_template_kwargs',{}),'enable_thinking':enabled}
                return b
            wrapped._spth34=True;return wrapped
        if llm and callable(getattr(llm,'_chat_body',None)) and not getattr(llm._chat_body,'_spth34',False):llm._chat_body=wrap_body(llm._chat_body)
        status.append({'pack':name,'ready':True,'thinking':bool(getattr(getattr(llm,'_chat_body',None),'_spth34',False))})
    return status
