"""Read-only catalog discovery and optional local translation. No upstream imports."""
import hashlib
import ipaddress
import json
import re
from urllib.parse import urlsplit
from pathlib import Path

DIALS = {'camera':'camera','light':'lighting','style':'styles','place':'places','wardrobe':'wardrobe','combat':'combat','explicit':'explicit','talkstyle':'talkstyle','lens':'optics','colour':'colour','fx':'fx','pose':'poses','fetish':'playbook','character':'archetypes','tv_show':'worlds','era':'era','accent':'accent','ambience':'ambience','music':'music'}
PACKS = ('ComfyUI-Hand-Tie-Clips','ComfyUI-SandTie-PromptRig')

def clean(v):
    if isinstance(v,list): return '\n'.join(str(x) for x in v if isinstance(x,str))
    return str(v or '')

def api_base(host, port):
    """Accept private IPv4, host:port, or HTTP /v1 URL; never public targets."""
    host=str(host or '').strip()
    if not host: raise ValueError('LM Studio host is required')
    raw=host if '://' in host else 'http://'+host
    u=urlsplit(raw)
    if u.scheme!='http' or u.username or u.password or u.query or u.fragment or u.path not in ('','/','/v1','/v1/'):
        raise ValueError('Use a LAN IPv4 or HTTP /v1 endpoint')
    ip=ipaddress.IPv4Address('127.0.0.1' if u.hostname=='localhost' else u.hostname)
    allowed=('127.0.0.0/8','10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')
    if not any(ip in ipaddress.IPv4Network(net) for net in allowed):
        raise ValueError('Use a private LAN IPv4 address or 127.0.0.1')
    port=u.port if u.port is not None else int(port)
    if not 1024<=port<=65535: raise ValueError('Invalid port (1024–65535)')
    return f'http://{ip}:{port}/v1'

def collect_combos(path, dial_entries):
    # Read literal built-in metadata, never execute upstream JavaScript.
    source=path.read_text(encoding='utf-8-sig')
    index={(x['category'],x['id']):x['label'] for x in dial_entries}
    pattern=r'\{\s*id\s*:\s*"(__builtin_[^"\\]+)"\s*,\s*label\s*:\s*("(?:\\.|[^"\\])*")\s*,\s*values\s*:\s*\{([^\n]*)'
    for m in re.finditer(pattern,source):
        cid,label,values=m.groups()
        label=json.loads(label)
        lines=[]
        for key,raw in re.findall(r'\b([a-z_]+)\s*:\s*"([^"\\]*)"',values):
            if key in DIALS:
                names=[index.get((key,i),i.replace('_',' ')) for i in raw.split(',') if i]
                if names: lines.append(f'{key}: '+', '.join(names))
            elif key in ('motion','energy','expression','life','talk_mode','sound_mode','pov','expr_read'):
                lines.append(f'{key}: {raw}')
        row=dict(category='combo',id=cid,label=label,group='SandTie Built-In Combos',rule='\n'.join(lines),aspect='',aspect_tip='',duration='',duration_tip='',multi_hop=False)
        row['key']=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]
        # Keep the v0.3.4 translation key unchanged; extra fields are for the editor.
        modes=re.search(r'dial_modes\s*:\s*\{([^{}]*)\}',values)
        flat=re.sub(r'dial_modes\s*:\s*\{[^{}]*\}', '', values)
        row['values']={key:raw for key,raw in re.findall(r'\b([a-z_]+)\s*:\s*"([^"\\]*)"',flat) if key in DIALS or key in ('motion','energy','expression','life','talk_mode','sound_mode','pov','expr_read','fx_timing')}
        if modes:row['values']['dial_modes']=dict(re.findall(r'\b([a-z_]+)\s*:\s*"([^"\\]*)"',modes[1]))
        yield row

def collect(roots):
    entries={}; packs=[]; errors=[]
    for root in roots:
        try:
            root=Path(root)
            if not root.is_dir(): continue
            for p in root.iterdir():
                if not p.is_dir(): continue
                if not (p.name.lower().startswith(tuple(x.lower() for x in PACKS)) or (p/'js/editor/sandtie_ui.js').is_file() and (p/'htc_sandtie/data').is_dir()): continue
                data=p/'htc_sandtie/data'
                if not data.is_dir(): continue
                packs.append(p.name)
                for cat,filename in DIALS.items():
                    path=data/('playbook.json' if cat=='fetish' else f'dials/{filename}.json')
                    try:
                        raw=json.loads(path.read_text(encoding='utf-8-sig'))
                        if cat=='fetish':
                            opts=[dict(v,id=k,label=v.get('title') or k.replace('_',' ').title()) for k,v in raw.items() if isinstance(v,dict)]
                        else: opts=raw.get('options',[])
                        for item in opts:
                            if not isinstance(item,dict) or not item.get('id') or not item.get('label'): continue
                            row={'category':cat,'id':str(item['id']),'label':str(item['label']),'group':clean(item.get('group')),'rule':'\n'.join(dict.fromkeys(clean(item.get(k)) for k in ('rule','description','note','shooting','styling','vocab','phrases') if item.get(k))), 'aspect':clean(item.get('aspect_best')), 'aspect_tip':clean(item.get('aspect_tip')), 'duration':clean(item.get('duration_best')), 'duration_tip':clean(item.get('duration_tip')), 'multi_hop':bool(item.get('multi_hop_only'))}
                            digest=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]
                            row['key']=digest
                            entries[digest]=row
                    except (OSError,ValueError,TypeError,AttributeError) as exc: errors.append(f'{p.name}/{filename}: {type(exc).__name__}')
                combo_path=p/'js/editor/sandtie_ui.js'
                if combo_path.is_file():
                    try:
                        combos=list(collect_combos(combo_path,list(entries.values())))
                        for row in combos: entries[row['key']]=row
                        if not combos: errors.append(f'{p.name}/combos: no recognized built-in literals')
                    except (OSError,ValueError) as exc: errors.append(f'{p.name}/combos: {type(exc).__name__}')
        except OSError as exc: errors.append(f'{root}: {type(exc).__name__}')
    return {'packs':sorted(set(packs)), 'entries':list(entries.values()),'errors':errors}

def final_content(message):
    """Only use final answer content, never reasoning_content as a translation."""
    content=message.get('content')
    if isinstance(content,list):
        content='\n'.join(x.get('text','') for x in content if isinstance(x,dict) and x.get('type') in ('text','output_text') and isinstance(x.get('text'),str))
    if not isinstance(content,str): return ''
    # Some local chat templates include thinking inline.
    content=re.sub(r'<(think|thinking|reasoning)\b[^>]*>.*?</\1\s*>','',content,flags=re.I|re.S)
    content=re.sub(r'<(think|thinking|reasoning)\b[^>]*>.*$','',content,flags=re.I|re.S)
    return content.strip()


def parse_reply(content, expected, *, single_key=None, diagnostics=None):
    """Accept arrays, wrapped arrays, individual objects and fenced/prose JSON.
    Keep only complete valid rows with expected keys; never guess missing fields.
    """
    content=final_content({'content':content})
    if not content: return {}
    out={}
    issues=set()
    ambiguous=set()
    def visit(value,depth=0):
        if depth>8: return
        if isinstance(value,list):
            for row in value: visit(row,depth+1)
        elif isinstance(value,dict):
            key=value.get('key'); label=value.get('label_th'); desc=value.get('description_th')
            if any(k in value for k in ('key','label_th','description_th')):
                # Only the explicitly keyless single-item request permits an omitted key.
                if key is None and single_key is not None: key=single_key
                if not isinstance(key,str) or key not in expected:
                    issues.add('missing or unexpected key'); return
                if not isinstance(label,str) or not label.strip() or not isinstance(desc,str) or not desc.strip():
                    issues.add('missing/empty label_th or description_th'); return
                # English technical names can be retained; description must be Thai.
                if not re.search('[ก-๙]',desc):
                    issues.add('description_th contains no Thai characters'); return
                if len(label)>500 or len(desc)>6000:
                    issues.add('field too long'); return
                row={'label_th':label.strip(),'description_th':desc.strip()}
                if key in out and out[key]!=row:
                    ambiguous.add(key); issues.add('conflicting rows for same key')
                out[key]=row
            else:
                for k in ('translations','results','items','data','rows','result'):
                    if k in value: visit(value[k],depth+1)
                for k,v in value.items():
                    if k in expected and isinstance(v,dict): visit({**v,'key':k},depth+1)
    # Local models sometimes escape angle brackets as Markdown inside JSON strings.
    # Remove only these invalid escapes (not valid escaped backslashes).
    content=re.sub(r'(?<!\\)((?:\\\\)*)\\([<>])',r'\1\2',content)
    decoder=json.JSONDecoder(); i=0
    while i<len(content):
        m=re.search(r'[\[{]',content[i:])
        if not m: break
        i+=m.start()
        try: value,end=decoder.raw_decode(content,i)
        except ValueError: i+=1; continue
        visit(value); i=end
    for key in ambiguous: out.pop(key,None)
    if diagnostics is not None:
        diagnostics.extend(sorted(issues) or ([] if out else ['no complete valid JSON translation object']))
    return out
