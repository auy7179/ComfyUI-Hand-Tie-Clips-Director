"""Local-only NEXT state endpoint. No graph writes or queue endpoints."""
import asyncio
import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit
from aiohttp import web
from .foundation import Store, valid_id
from .bridge import probe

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


def dispatch(root, body):
    if not isinstance(body, dict):
        raise ValueError('request must be an object')
    action = body.get('action')
    if action == 'probe':
        return probe(body.get('object_info'), body.get('node', 'HandTieClips'))
    store = Store(root)
    if action == 'list':
        return inventory(store)
    if action == 'create':
        return store.create(body['id'], body['mode'])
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
