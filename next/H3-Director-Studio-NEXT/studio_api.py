"""Local-only NEXT state endpoint. No graph writes or queue endpoints."""
import asyncio
import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit
from aiohttp import web
from .foundation import Store, valid_id, digest, validate, require, atomic_write, canonical
from .bridge import probe, compile_reference_preview
from .creative import models, write_scene, prepare_graph
from .native_trial import prepare_trial, approve_render

VERSION = json.loads(Path(__file__).with_name('NEXT_VERSION.json').read_text(encoding='utf-8'))
MAX_BODY = 5 * 1024 * 1024
ROUTE = '/director_next/v1/studio'


def local_request(request):
    try:
        peer = ipaddress.ip_address(request.remote or '')
        if not (peer.is_loopback or (getattr(peer, 'ipv4_mapped', None) and peer.ipv4_mapped.is_loopback)):
            return False
        host = urlsplit('http://' + request.host)
        if host.hostname not in ('localhost', '127.0.0.1', '::1'):
            return False
        if request.headers.get('X-Director-Next') != '1' or request.content_type != 'application/json':
            return False
        if request.headers.get('Sec-Fetch-Site') == 'cross-site':
            return False
        origin = request.headers.get('Origin')
        if origin:
            o = urlsplit(origin)
            if o.scheme not in ('http', 'https') or o.netloc.lower() != request.host.lower():
                return False
        return True
    except (ValueError, TypeError):
        return False


def inventory(store):
    rows, warnings = [], []
    for path in sorted(store.root.glob('*.json')):
        try:
            pid = valid_id(path.stem)
        except ValueError:
            continue  # backup filenames deliberately excluded
        try:
            p = store.read(pid)
            title = p['settings'].get('title')
            rows.append({'id': pid, 'mode': p['mode'], 'revision': p['revision'],
                         'title': title[:120] if isinstance(title, str) and title.strip() else pid})
        except (OSError, ValueError, TypeError, KeyError):
            warnings.append('Unreadable production: ' + pid)
    return {'productions': rows, 'warnings': warnings, 'version': VERSION}


# Read existing library snapshots without invoking the Native Bible seed/prune path.
def read_library(root):
    user = Path(root).resolve().parent.parent
    warnings = []

    def load(rel, default):
        path = user / rel
        if any(p.is_symlink() for p in (path, *path.parents) if p != user and user in p.parents):
            warnings.append('Unsafe library path: ' + rel)
            return default
        if not path.is_file():
            warnings.append('Library file not found: ' + rel)
            return default
        try:
            with path.open('rb') as f:
                data = f.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise ValueError('library too large')
            return json.loads(data)
        except (OSError, ValueError):
            warnings.append('Cannot read library: ' + rel)
            return default

    bank = load('default/htc_sandtie/ref_bank.json', [])
    profiles = load('sandpies_th_en/character_registry.json', {})
    items = bank.get('items', []) if isinstance(bank, dict) else bank
    if not isinstance(items, list) or not isinstance(profiles, dict):
        raise ValueError('Unknown library schema')
    rows, seen = [], {}
    def s(value, limit=400):
        return value.strip()[:limit] if isinstance(value, str) else ''
    for item in items:
        if not isinstance(item, dict):
            continue
        source = item.get('source', 'image')
        file = s(item.get('file'), 1000).replace('\\', '/')
        if source not in ('image', 'refmod') or not file or ':' in file or any(x in ('', '.', '..') for x in file.split('/')) or any(ord(c) < 32 for c in file):
            continue
        if source == 'image' and '/' in file:
            continue
        if source == 'refmod' and file.lower().endswith('.safetensors'):
            file = file[:-12]
        if not file:
            continue
        key = source + ':' + file
        if key in seen:
            seen[key]['ambiguous'] = True
            continue
        meta = profiles.get(key, {})
        if not isinstance(meta, dict):
            meta = {}
        kind = meta.get('asset_type') or meta.get('role') or {'place':'background','prop':'prop'}.get(item.get('role'), 'unknown')
        kind = {'character':'identity','location':'background','place':'background','subject':'unknown'}.get(kind, kind) if isinstance(kind,str) else 'unknown'
        if kind not in ('identity','wardrobe','bodyshape','background','prop','product','pose_motion','style','helper','generic'):
            kind = 'unknown'
        members = item.get('members')
        members = members if isinstance(members,list) and members and all(type(n) is int and n >= 0 for n in members) and len(set(members)) == len(members) else None
        row = {'asset_id':'asset-'+digest(key)[:32], 'source':source, 'file':file,
               'label':s(meta.get('asset_name'),120) or s(item.get('name'),120) or file,
               'tag':s(item.get('tag'),80), 'role':kind, 'owner_hint':s(meta.get('owner'),80),
               'description':s(item.get('desc'),4000), 'profile_notes':s(meta.get('profile_notes'),2500),
               'voice_hint':s(meta.get('voice_file')) or s(item.get('voice')),
               'voice_policy':s(meta.get('voice_mode'),40), 'members':members,
               'voice_profile':s(meta.get('voice_file')), 'voice_bible':s(item.get('voice')),
               'voice_conflict':bool(s(meta.get('voice_file')) and s(item.get('voice')) and s(meta.get('voice_file')) != s(item.get('voice'))),
               'ambiguous':False}
        seen[key] = row
        rows.append(row)
        if len(rows) >= 2000:
            warnings.append('Library limited to first 2000 entries')
            break
    return {'assets':rows,'warnings':warnings,'source':'saved_bible_and_profiles','media_verified':False}


def review_refs(root, production):
    p = validate(production)
    catalog = read_library(root)
    rows = {r['asset_id']:r for r in catalog['assets']}
    refs = {r['id']:r for r in p['refs']}
    issues = list(catalog['warnings'])
    notes = []
    for r in p['refs']:
        label = str(r.get('label') or r['asset_id'])[:120]
        current = rows.get(r['asset_id'])
        saved = r.get('asset')
        if not current or not isinstance(saved, dict):
            issues.append(label + ': missing catalog asset or Test ID')
            continue
        if current['ambiguous'] or current['role'] == 'unknown':
            issues.append(label + ': ambiguous or unknown role')
        keys = ('source','file','tag','role','voice_hint','voice_policy','members','owner_hint')
        if any(current.get(k) != saved.get(k) for k in keys):
            issues.append(label + ': catalog changed; reopen REF')
        if current['role'] in ('wardrobe','pose_motion','bodyshape'):
            owner = refs.get(r.get('owner_ref'))
            owner_asset = rows.get(owner['asset_id']) if owner else None
            if not owner_asset or owner_asset['role'] != 'identity' or owner_asset['ambiguous']:
                issues.append(label + ': missing confirmed identity owner')
        if current['source'] == 'refmod':
            members = r.get('members')
            if r.get('member_header_checked') is not True or not isinstance(members,list) or not members or any(type(i) is not int or i < 0 for i in members) or len(set(members)) != len(members):
                issues.append(label + ': inspect and select members')
        if current['role'] == 'identity':
            if current['voice_conflict']:
                notes.append(label + ': voice metadata differs (profile/Bible); Native priority preserved')
            if r.get('voice_review') != 'no_reference':
                notes.append(label + ': Native voice runtime not tested')
    return {'id':p['id'], 'revision':p['revision'], 'issues':issues, 'notes':notes, 'media_verified':False, 'queue_allowed':False}


# NEXT-only shared organization. Asset identity stays keyed by the immutable
# source/file-derived asset_id. No writes to Native Bible or profiles.
def validate_organization(value):
    require(isinstance(value, dict) and set(value) == {'schema','revision','assets','collections'}, 'invalid library organization')
    require(type(value['schema']) is int and value['schema'] == 1, 'unsupported library schema')
    require(type(value['revision']) is int and value['revision'] >= 0, 'invalid library revision')
    require(isinstance(value['assets'],dict) and len(value['assets']) <= 4000, 'invalid asset metadata')
    require(isinstance(value['collections'],list) and len(value['collections']) <= 200, 'invalid collections')
    def label(s, limit, empty=False):
        require(isinstance(s,str) and len(s) <= limit and (empty or bool(s.strip())) and all(ord(c)>=32 for c in s), 'invalid group/tag/name')
    def asset_id(s):
        valid_id(s); require(s.startswith('asset-') and len(s)==38 and all(c in '0123456789abcdef' for c in s[6:]), 'invalid catalog asset id')
    for aid, m in value['assets'].items():
        asset_id(aid); require(isinstance(m,dict) and set(m)=={'group','tags','favorite'}, 'invalid asset metadata row')
        label(m['group'],100,True);require(type(m['favorite']) is bool, 'invalid favorite')
        require(isinstance(m['tags'],list) and len(m['tags'])<=24, 'invalid tags')
        for t in m['tags']: label(t,60)
        require(len(set(m['tags']))==len(m['tags']), 'duplicate tags')
    ids=set()
    for c in value['collections']:
        require(isinstance(c,dict) and set(c)=={'id','name','asset_ids'}, 'invalid collection')
        cid=valid_id(c['id']);require(cid not in ids,'duplicate collection id');ids.add(cid);label(c['name'],120)
        require(isinstance(c['asset_ids'],list) and 0 < len(c['asset_ids']) <= 2000, 'invalid collection assets')
        for aid in c['asset_ids']: asset_id(aid)
        require(len(set(c['asset_ids']))==len(c['asset_ids']), 'duplicate collection asset')
    data=canonical(value);require(len(data.encode('utf-8'))<=2*1024*1024,'library organization too large')
    return json.loads(data)


def org_root(root):
    parent=Path(root).parent
    target=parent/'library'
    require(not parent.is_symlink() and not target.is_symlink(),'unsafe library organization directory')
    return target


def read_organization(root):
    path=org_root(root)/'organization.json'
    require(not path.is_symlink(),'unsafe library organization file')
    if not path.exists():return {'schema':1,'revision':0,'assets':{},'collections':[]}
    with path.open('rb') as f:
        data=f.read(2*1024*1024+1)
    require(len(data)<=2*1024*1024,'library organization too large')
    return validate_organization(json.loads(data))


def save_organization(root, value, expected_revision):
    value=validate_organization(value)
    store=Store(org_root(root))
    with store.locked('organization'):
        old=read_organization(root)
        require(type(expected_revision) is int and old['revision']==expected_revision==value['revision'],'stale library organization')
        canonical_groups={}
        roles={a['asset_id']:a['role'] for a in read_library(root)['assets']}
        def norm_group(x):return ' '.join(x.split())
        # Favor existing spelling for same role; never combine groups across roles.
        for aid,m in old['assets'].items():
            if aid in roles and m['group']:
                g=norm_group(m['group']);canonical_groups.setdefault((roles[aid],g.casefold()),g)
        for aid,m in value['assets'].items():
            if aid in roles and m['group']:
                g=norm_group(m['group']);m['group']=canonical_groups.setdefault((roles[aid],g.casefold()),g)
        value['revision']+=1
        atomic_write(store.path('organization','.last-good.json'),old)
        atomic_write(store.path('organization'),value)
        require(read_organization(root)==value,'library readback failed')
    return value


def dispatch(root, body):
    if not isinstance(body, dict):
        raise ValueError('request must be an object')
    action = body.get('action')
    if action == 'library':
        return read_library(root)
    if action == 'library_org':
        return read_organization(root)
    if action == 'save_library_org':
        return save_organization(root,body['organization'],body['expected_revision'])
    if action == 'review_refs':
        return review_refs(root, body['production'])
    if action == 'compile_refs':
        return compile_reference_preview(body['production'], read_library(root)['assets'], body.get('headers', {}))
    if action == 'llm_models':
        return models(body['url'])
    if action == 'write_scene':
        return write_scene(body['production'], read_library(root)['assets'], body.get('headers', {}), body['vocab'], body['settings'])
    if action == 'approve_render':
        return approve_render(body['production'], body['graph'], body['node_id'], body['object_info'], body['info_text'], body['log_text'])
    if action == 'prepare_trial':
        return prepare_trial(body['production'], body['graph'], body['node_id'], body['object_info'])
    if action == 'prepare_graph':
        return prepare_graph(body['production'], body['graph'], body['node_id'], body['object_info'])
    if action == 'probe':
        return probe(body.get('object_info'), body.get('node', 'HandTieClips'))
    store = Store(root)
    if action == 'list':
        return inventory(store)
    if action == 'create':
        return store.create(body['id'], body['mode'])
    if action == 'duplicate':
        return store.duplicate(body['id'], body['new_id'], body['expected_revision'])
    if action == 'read':
        return store.read(body['id'])
    if action == 'save':
        return store.save(body['production'], body['expected_revision'])
    if action == 'restore':
        return store.restore(body['id'], body['expected_revision'])
    raise ValueError('unknown action')


def register(routes, root):
    @routes.post(ROUTE)
    async def studio(request):
        def reply(payload, status=200):
            return web.json_response(payload, status=status, headers={'Cache-Control': 'no-store'})
        if not local_request(request):
            return reply({'error': 'NEXT requires a local same-origin ComfyUI session (localhost).'}, 403)
        try:
            data = bytearray()
            async for chunk in request.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > MAX_BODY:
                    return reply({'error': 'request too large'}, 413)
            body = json.loads(data)
            result = await asyncio.to_thread(dispatch, root, body)
            return reply({'result': result})
        except FileExistsError:
            return reply({'error': 'Production exists or is locked; retry or inspect offline.'}, 409)
        except FileNotFoundError:
            return reply({'error': 'Production or backup not found.'}, 404)
        except (ValueError, TypeError, KeyError) as exc:
            return reply({'error': str(exc)[:240]}, 400)
        except OSError:
            return reply({'error': 'Production storage error; no automatic recovery.'}, 500)
    return studio
