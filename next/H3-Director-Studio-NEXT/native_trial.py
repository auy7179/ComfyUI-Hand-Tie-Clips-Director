"""Native dry-run handoff: explicit target, pinned implementation, no queue API.
Only the existing Native dry_run path is enabled; real render remains unqualified.
"""
import copy
import hashlib
import importlib
from pathlib import Path
from .foundation import digest, require
from .creative import prepare_graph

PINNED = {
    'h3_ref_chain.py':'9bd3085c93ed7b71f107d18d6e2951b82be70086',
    'refs.py':'12f58dfe44dabe43deaa25d81ef827be92852f33',
    'plan.py':'e6ed0be19a3cf5a2702e2e3b382e63581252390c',
    'media.py':'33806e0999dc582c39eee49f4d48dc52fd7f9657',
    'refmod.py':'b10a05c0070eaa1f3401c076ddc8a745e9f2b8f6',
}

# Restrict the first trial to the continuous path the timing solver models.
# Changes are explicit and confined to a duplicate workflow. No queue calls.
TRIAL = {'dry_run':'on','voice_every_hop':'speaking','cache_hops':'off',
         'pin_mech':'auto','hop_script':'next','render_from':0,'render_through':0}
CONFLICTS = ('voice_file','voice_2_file','voice_3_file','master_audio_file',
             'reference_video_file','reference_video_2_file','reference_video_3_file',
             'start_image_file','soundtrack_file','swap_script','swap_refs',
             'dialogue_audio_file','prompt_prefix','prompt_suffix')


def git_blob(path):
    raw = path.read_bytes()
    # Exact Git blob or checkout CRLF only, no whitespace normalization.
    return [hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            for data in (raw,raw.replace(b'\r\n',b'\n'))]


def native_source(node_class):
    import nodes
    cls = nodes.NODE_CLASS_MAPPINGS.get(node_class)
    require(cls is not None, 'Native node class not installed')
    module = importlib.import_module(cls.__module__)
    path = Path(module.__file__).resolve()
    require(path.name == 'h3_ref_chain.py', 'Unsupported Native module path; inspect installed source')
    for filename, expected in PINNED.items():
        file = path.parent / filename
        require(file.is_file() and not file.is_symlink(), 'Native source missing: '+filename)
        hashes = git_blob(file)
        require(expected in hashes, 'Native source differs: '+filename+' '+hashes[-1]+'; send installed revision before dry-run')
    return module


def prepare_trial(p, graph, node_id, object_info, source_check=None):
    result = prepare_graph(p, graph, node_id, object_info)
    original = graph[node_id]['inputs']
    source_check = source_check or native_source
    module = source_check(graph[node_id]['class_type'])
    # These checks use the real Native parser when running on ComfyUI.
    target = result['graph'][node_id]['inputs']
    native_refs = module._refs.parse_ref_plan(target['ref_plan'])
    shots = module._plan.parse_plan(target['shot_plan'])
    module._plan.validate_shot_refs(shots, native_refs['refs'])
    for key in CONFLICTS:
        require(original.get(key) in (None,'','None'), 'First trial: clear Native '+key+' on a duplicate workflow')
    require(original.get('dialogue_lock','off') == 'off', 'First trial: Native dialogue_lock must be off')
    require(original.get('quality','final') == 'final', 'First trial: Native quality must be final')
    fields = object_info[graph[node_id]['class_type']]['input']
    fields = {**fields.get('required',{}), **fields.get('optional',{})}
    for k,v in TRIAL.items():
        require(k in fields and k in original and not isinstance(original[k],(list,dict)), 'First trial: missing/linked Native widget '+k)
        target[k] = v
    result['candidate_digest'] = digest(result['graph'])
    result['trial_changes'] = {k:target[k] for k in ('shot_plan','ref_plan',*TRIAL)}
    result['trial_status'] = 'native_parser_passed_dry_run_only'
    result['diagnostics'] += ['PINNED_NATIVE_FILES_MATCHED','NATIVE_PARSER_PASSED','DRY_RUN_ONLY_NO_SAMPLING','REAL_RENDER_REQUIRES_NATIVE_DRY_RUN_EVIDENCE']
    return result


def approve_render(p, graph, node_id, object_info, info_text, log_text, source_check=None):
    """Manual evidence gate for this limited FILM trial. Never sends a queue request.

    The pasted Native info and console excerpt must be from the same duplicate
    workflow's immediately preceding dry run. This verifies the evidence, not
    its provenance, and cannot certify audio/visual quality before GPU render.
    """
    import re
    require(isinstance(info_text,str) and 0<len(info_text)<=150000, 'Paste Native DRY RUN info output')
    require(isinstance(log_text,str) and 0<len(log_text)<=150000, 'Paste Native per-hop voice ref console lines')
    trial=prepare_trial(p,graph,node_id,object_info,source_check)
    require(trial['graph']==graph, 'Current workflow differs from the prepared dry run')
    draft=p['draft']['creative'];hops=draft['hops'];timing=draft['timing']
    summary=re.search(r'DRY RUN\s*-\s*(\d+) hop\(s\) compiled, nothing rendered\.[^\n]*?would deliver (\d+) frames\s*\(([\d.]+)s\)',info_text)
    require(summary is not None,'Native DRY RUN summary missing')
    require(int(summary[1])==len(hops),'Native hop count differs')
    require(int(summary[2])==timing['frames'],'Native frame count differs from the prepared plan')
    require(abs(int(summary[2])/timing['fps']-timing['target_seconds'])<=1.0,'Native duration differs from target by more than 1 second')
    chunks=re.split(r'(?m)^===== hop (\d+) prompt =====\s*$',info_text)
    require(len(chunks)==1+2*len(hops),'Native compiled prompt blocks missing/duplicated')
    logs={}
    for m in re.finditer(r'(?m)^.*?hop (\d+): voice ref (.*?) \(voice_every_hop=speaking\)\s*$',log_text):
        n=int(m[1]);require(n not in logs,'Duplicate voice log for hop '+str(n))
        payload=m[2].strip()
        if payload=='none attached':tags=[]
        else:
            mm=re.fullmatch(r'((?:@[A-Za-z0-9_]+)(?:, @[A-Za-z0-9_]+)*) attached \((\d+) clip\(s\) as <Audio>\)',payload)
            require(mm is not None,'Unexpected/global voice attachment in hop '+str(n))
            tags=re.findall(r'@([A-Za-z0-9_]+)',mm[1]);require(len(tags)==int(mm[2]) and len(set(tags))==len(tags),'Voice count mismatch in hop '+str(n))
        logs[n]=tags
    require(set(logs)==set(range(1,len(hops)+1)), 'Paste exactly one current voice ref line per hop')
    identities={r['tag']:r['subject'] for r in draft['ref_plan']['refs'] if r.get('subject') is not None and r['retention']=='fully_preserved'}
    verified=[]
    for n,h in enumerate(hops,1):
        require(int(chunks[2*n-1])==n,'Compiled hop order differs')
        block=chunks[2*n]
        expected=[d for i in h['beats'] for d in draft['beats'][i-1]['dialogue']]
        speakers={d['speaker'] for d in expected}
        require(set(logs[n])==speakers, 'Hop '+str(n)+': attached voices '+str(logs[n])+' differ from speakers '+str(sorted(speakers)))
        # Native is responsible for Audio ordinals; we only audit its actual bindings.
        bindings=[]
        for m in re.finditer(r'<Audio (\d+)> is the voice-timbre reference for <Subject (\d+)>',block):bindings.append((int(m[1]),int(m[2])))
        for m in re.finditer(r'<Subject (\d+)>(?:\s*\(S\d+\))? speaks with the voice in <Audio (\d+)> as a timbre reference',block):bindings.append((int(m[2]),int(m[1])))
        require(len(bindings)==len(speakers) and {s for _,s in bindings}=={identities[t] for t in speakers} and len({a for a,_ in bindings})==len(bindings),'Hop '+str(n)+': Native Audio/Subject binding differs')
        lines=list(re.finditer(r'<d>\s*\[Thai(?:[^\]]*)\]\s*(.*?)</d>',block,re.S))
        require(block.count('<d>')==block.count('</d>')==len(lines)==len(expected),'Hop '+str(n)+': dialogue count/language differs')
        prev=0
        for line,d in zip(lines,expected):
            require(line[1].strip()==d['text'],'Hop '+str(n)+': Thai dialogue changed')
            prefix=block[prev:line.start()];ids=re.findall(r'\(S(\d+)\)',prefix)
            require(ids and int(ids[-1])==identities[d['speaker']],'Hop '+str(n)+': speaker marker differs')
            prev=line.end()
        verified.append({'hop':n,'speakers':sorted(speakers),'native_audio_bindings':bindings})
    out=copy.deepcopy(graph);out[node_id]['inputs']['dry_run']='off'
    return {'graph':out,'graph_digest':digest(graph),'candidate_digest':digest(out),'target':node_id,'verified_hops':verified,'frames':int(summary[2]),'queue_allowed':False,'status':'dry_evidence_accepted_manual_render'}
