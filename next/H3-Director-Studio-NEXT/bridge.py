"""Read-only Native capability and graph-export spike. No queue/execute API."""
import copy
import re
from fractions import Fraction
from .foundation import canonical, digest, require, validate

BASE = 'f8ed819583df839167f43dc30a8abb67d20e06be'
NODES = ('HandTieClips', 'H3RefChain')
WIRES = ('model', 'clip', 'vae', 'audio_vae')
PLAN_FIELDS = ('shot_plan', 'ref_plan')
FRAME_TABLE = {5:124,6:141,7:175,8:192,9:209,10:243,11:260,12:294,13:311,14:328,15:362,16:379,17:413,18:430,19:464,20:481,21:498,22:532,23:549,24:583,25:600,26:617,27:651,28:668,29:702,30:719}
# Source table above is checked against pinned Native in the fixture audit.
OVERLAPS = {'0.2 s':5, '0.9 s':22, '1.6 s':39}


def probe(object_info, node_class='HandTieClips'):
    require(node_class in NODES, 'unsupported target class')
    info = object_info.get(node_class) if isinstance(object_info, dict) else None
    if not isinstance(info, dict):
        return {'node':node_class, 'schema_status':'missing', 'fingerprint':None, 'queue_allowed':False, 'runtime':'unknown'}
    inputs = info.get('input', {})
    require(isinstance(inputs, dict), 'invalid object_info input schema')
    fields = {}
    for section in ('required', 'optional'):
        rows = inputs.get(section, {})
        require(isinstance(rows, dict), 'invalid input group')
        fields.update(rows)
    missing = sorted(set(WIRES + PLAN_FIELDS) - set(fields))
    return {'node':node_class, 'schema_status':'compatible_shape' if not missing else 'missing_fields',
            'missing':missing, 'fields':sorted(fields), 'fingerprint':digest(info),
            'runtime':'unknown', 'queue_allowed':False, 'voice_isolation':'unknown',
            'per_hop_members':'unknown', 'cache_compatibility':'unknown', 'installed_revision':'unknown'}


def estimate_baseline(labels, overlap):
    """Static continuous-join arithmetic only, no runtime assertion."""
    require(isinstance(labels, list) and 1 <= len(labels) <= 24 and all(type(x) is int and x in FRAME_TABLE for x in labels), 'invalid duration labels')
    require(overlap in OVERLAPS, 'unknown overlap')
    frames = sum(FRAME_TABLE[x] for x in labels) - OVERLAPS[overlap] * (len(labels)-1)
    seconds = Fraction(frames, 24)
    return {'source':BASE, 'status':'static_estimate', 'frames':frames, 'fps':24,
            'seconds_fraction':[seconds.numerator, seconds.denominator], 'nominal_seconds':sum(labels)}


def inspect_plans(shot_plan, ref_plan):
    """Partial structural checks, never effective media or native certification."""
    require(isinstance(shot_plan, dict) and isinstance(shot_plan.get('shots'), list) and 1 <= len(shot_plan['shots']) <= 24, 'invalid shots')
    require(isinstance(ref_plan, dict) and isinstance(ref_plan.get('refs'), list), 'invalid refs')
    tags = []
    for row in ref_plan['refs']:
        require(isinstance(row, dict) and isinstance(row.get('tag'), str) and bool(row['tag']), 'missing tag')
        require(row['tag'] not in tags, 'duplicate tag')
        tags.append(row['tag'])
        shots = row.get('shots')
        require(shots is None or (isinstance(shots,list) and all(type(x) is int and 1 <= x <= len(shot_plan['shots']) for x in shots)), 'invalid register schedule')
        members = row.get('members')
        require(members is None or (isinstance(members,list) and bool(members) and all(type(x) is int and x >= 0 for x in members) and len(set(members)) == len(members)), 'invalid member subset')
    for i, shot in enumerate(shot_plan['shots']):
        require(isinstance(shot,dict) and isinstance(shot.get('beat'),str) and shot['beat'].strip(), 'missing beat')
        refs = shot.get('refs')
        require(refs is None or (isinstance(refs,list) and all(isinstance(t,str) and t in tags for t in refs) and len(set(refs)) == len(refs)), 'unknown or duplicate shot ref')
        if shot.get('anchor') == 'restart':
            require(i > 0 and bool(refs) and (shot.get('directives') or {}).get('join') in ('hard_cut','match_cut'), 'restart needs explicit refs and cut in this export subset')


def export_candidate(production, graph, node_id, object_info, shot_plan, ref_plan):
    p = validate(production)
    require(p['mode'] == 'film', 'only film graph export spike; other modes not qualified')
    require(isinstance(graph,dict) and isinstance(node_id,str) and node_id in graph, 'explicit target required')
    target = graph[node_id]
    require(isinstance(target,dict), 'invalid target node')
    caps = probe(object_info, target.get('class_type'))
    require(caps['schema_status'] == 'compatible_shape', 'native schema incomplete')
    inputs = target.get('inputs')
    require(isinstance(inputs,dict), 'invalid graph inputs')
    for key in WIRES:
        link = inputs.get(key)
        require(isinstance(link,list) and len(link)==2 and isinstance(link[0],str) and link[0] in graph and link[0]!=node_id and type(link[1]) is int and link[1]>=0, 'missing wire: '+key)
    inspect_plans(shot_plan, ref_plan)
    original = digest(graph)
    result = copy.deepcopy(graph)
    result[node_id]['inputs']['shot_plan'] = canonical(shot_plan)
    result[node_id]['inputs']['ref_plan'] = canonical(ref_plan)
    return {'production_id':p['id'], 'revision':p['revision'], 'production_digest':digest(p),
            'graph_digest':original, 'engine_fingerprint':caps['fingerprint'], 'target':node_id,
            'graph':result, 'candidate_digest':digest(result), 'queue_allowed':False,
            'diagnostics':['STATIC_EXPORT_ONLY','NATIVE_RUNTIME_UNVERIFIED','VOICE_ISOLATION_UNVERIFIED','EFFECTIVE_MEDIA_UNVERIFIED','CACHE_UNVERIFIED']}


def assert_fresh(candidate, production, graph, object_info):
    p = validate(production)
    require(p['id']==candidate['production_id'] and p['revision']==candidate['revision'] and digest(p)==candidate['production_digest'], 'stale production')
    require(digest(graph)==candidate['graph_digest'], 'stale graph')
    require(digest(candidate['graph'])==candidate['candidate_digest'], 'candidate changed')
    caps = probe(object_info, graph[candidate['target']]['class_type'])
    require(caps['fingerprint']==candidate['engine_fingerprint'], 'stale engine schema')


def compile_reference_preview(production, catalog, headers):
    """Pure ordered register candidate; never certifies native media or queues.

    Header metadata is supplied by the live UI GET. Bundle loader follows
    native member index order, not selection click order. Do not emit guessed
    Picture/Audio ordinals. Native may expand looks, inject pin media, and
    inherit RefMod voice; those remain runtime checks.
    """
    p = validate(production)
    require(isinstance(catalog, list) and isinstance(headers, dict), 'invalid catalog/header snapshot')
    rows = {a['asset_id']: a for a in catalog}
    refs, subjects, mapping, errors, notes = [], {}, [], [], []
    active = p['refs']
    subject_ids = {}
    for r in active:
        a = rows.get(r['asset_id'])
        if a and not a.get('ambiguous') and a.get('role') == 'identity':
            subject_ids[r['id']] = len(subject_ids) + 1
    tags, seen_assets = set(), set()
    total = {'image_rows':0,'selected_visual_members':0,'video_members':0,'voice_candidates':0}
    for i, r in enumerate(active, 1):
        a = rows.get(r['asset_id'])
        name = str(r.get('label') or r['asset_id'])[:120]
        def error(message): errors.append(name + ': ' + message)
        def note(message): notes.append(name + ': ' + message)
        if not a or not isinstance(r.get('asset'), dict):
            error('missing catalog asset or Test ID'); continue
        if r['asset_id'] in seen_assets:
            error('duplicate Asset'); continue
        seen_assets.add(r['asset_id'])
        if a.get('ambiguous') or a.get('role') == 'unknown':
            error('ambiguous/unknown asset role'); continue
        keys = ('source','file','tag','role','voice_hint','voice_policy','members','owner_hint')
        if any(a.get(k) != r['asset'].get(k) for k in keys):
            error('catalog changed; reopen REF'); continue
        tag = str(a.get('tag') or '').lstrip('@')
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_-]{0,79}', tag) or tag in tags:
            error('missing/duplicate/invalid native tag'); continue
        tags.add(tag)
        role = a['role']; subject = subject_ids.get(r['id'])
        if role in ('wardrobe','bodyshape','pose_motion'):
            subject = subject_ids.get(r.get('owner_ref'))
            if subject is None: error('missing active identity owner'); continue
        row = {'tag':tag,'file':a['file'],'source':a['source'],'subject':subject,
               'retention':('fully_preserved' if role=='identity' else 'partially_copy' if role in ('wardrobe','bodyshape') else 'prop' if role in ('prop','product','helper') else 'reference'),
               'desc':a.get('description') or ''}
        if role == 'identity':
            if re.search(r'@[A-Za-z0-9_]+', name): error('subject name contains reference token'); continue
            subjects[str(subject)] = {'name':name,'locked':'','context':''}
        entry = {'rail_order':i,'ref_id':r['id'],'tag':tag,'name':name,'subject':subject,'role':role,'members':None,'voice':'not applicable'}
        inherited = ''
        if a['source']=='refmod':
            h = headers.get(r['id'])
            if not isinstance(h,dict) or h.get('ok') is not True or not isinstance(h.get('members'),list):
                error('fresh Native member header unavailable'); continue
            members = h['members']; by_index = {}
            for m in members:
                if isinstance(m,dict) and type(m.get('index')) is int and m['index']>=0 and m['index'] not in by_index:
                    by_index[m['index']] = m
            chosen = r.get('members')
            if isinstance(chosen,list) and all(type(x) is int and x in by_index for x in chosen) and len(set(chosen))==len(chosen):
                visual = [x for x in chosen if by_index[x].get('kind') in ('image','video')]
                if len(visual)!=len(chosen): note('Audio/nonvisual members excluded from visual subset; Native voice preserved')
                chosen = visual
            if len(by_index)!=len(members) or not isinstance(chosen,list) or not chosen or any(type(x) is not int or x not in by_index or by_index[x].get('kind') not in ('image','video') for x in chosen) or len(set(chosen))!=len(chosen):
                error('invalid/empty visual member subset'); continue
            # Native load_bundle_visuals iterates original member indices.
            chosen = sorted(chosen); row['members']=chosen;entry['members']=chosen
            total['selected_visual_members']+=sum(by_index[x]['kind']=='image' for x in chosen)
            total['video_members']+=sum(by_index[x]['kind']=='video' for x in chosen)
            inherited = (h.get('voice') or {}).get('file','') if isinstance(h.get('voice'),dict) else ''
            if h.get('kind') != 'bundle': note('non-bundle member filtering/expansion requires runtime check')
        else:
            total['image_rows']+=1
        if role=='identity':
            # Preserve native row/inherited semantics. Never guess from image names.
            bible = a.get('voice_bible') or ''
            profile = a.get('voice_profile') or ''
            selected = bible or inherited
            if r.get('voice_review')=='no_reference':
                entry['voice']='no reference requested'
                if inherited: error('native inherited voice cannot be disabled safely in this preview')
            elif selected:
                entry['voice']=selected + (' (Bible row)' if bible else ' (native inherited)')
                total['voice_candidates']+=1
                if bible:
                    if not isinstance(bible,str) or any(c in bible for c in '/\\:') or bible in ('.','..'):
                        error('invalid voice filename')
                    else: row['voice']=bible
                if len({x for x in (profile,bible,inherited) if x})>1:
                    note('voice metadata differs; retaining Native Bible/inherited priority; no identity inferred')
            else:
                entry['voice']='no native reference; generate voice later'
                if profile: note('profile-only voice is not injected automatically')
        elif inherited:
            error('non-identity RefMod has inherited voice; isolation not proven')
        trim = r.get('voice_trim')
        if trim is not None:
            import math
            if role!='identity' or r.get('voice_review')=='no_reference' or not isinstance(trim,dict) or trim.get('file')!=(bible or inherited) or not (bible or inherited):
                error('voice trim no longer matches native voice; reopen REF')
            else:
                start,end=trim.get('start'),trim.get('end')
                if type(start) not in (int,float) or type(end) not in (int,float) or not math.isfinite(start) or not math.isfinite(end) or start<0 or end<=start or end>3600:
                    error('invalid voice trim')
                elif any(c in trim['file'] for c in '/\\:'):
                    error('invalid voice filename')
                else:
                    row.update(voice=trim['file'],voice_start=start,voice_end=end)
                    entry['voice'] += f' · {start:g}–{end:g}s'
        refs.append(row); mapping.append(entry)
    if not active: errors.append('No Active REFS')
    if total['image_rows']>9: errors.append('Plain image rows exceed baseline 9 per encode if all active')
    if total['image_rows']+total['selected_visual_members']>20: notes.append('Selected image count exceeds 20 if all active; schedule by hop before render')
    if total['video_members']>3: notes.append('Selected video count exceeds 3 if all active; schedule by hop')
    if total['voice_candidates']>3: notes.append('Voice candidates exceed 3 if all active; schedule by hop')
    return {'production_id':p['id'],'revision':p['revision'],'production_digest':digest(p),
            'status':'blocked' if errors else 'draft_preview','errors':errors,'notes':notes,
            'mapping':mapping,'counts':total,'ref_plan':{'refs':refs,'subjects':subjects} if not errors else None,
            'media_verified':False,'queue_allowed':False,'source':BASE}
