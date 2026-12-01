"""Read-only Native capability and graph-export spike. No queue/execute API."""
import copy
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
