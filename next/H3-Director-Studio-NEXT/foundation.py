"""NEXT production state, independent of ComfyUI and the legacy Studio."""
import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path

SCHEMA = 1
MODES = ('film', 'mv', 'swap')
FIELDS = {'schema', 'id', 'revision', 'mode', 'brief', 'chat', 'refs', 'draft', 'settings', 'history'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def valid_id(value):
    require(isinstance(value, str) and re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', value), 'invalid id')
    require(value not in {'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}, 'reserved id')
    return value


def new_production(pid, mode):
    return validate(dict(schema=SCHEMA, id=pid, revision=0, mode=mode, brief='', chat=[], refs=[], draft={}, settings={}, history=[]))


def validate(value):
    require(isinstance(value, dict) and set(value) == FIELDS, 'unknown or missing production fields')
    require(type(value['schema']) is int and value['schema'] == SCHEMA, 'unsupported schema; no implicit migration')
    valid_id(value['id'])
    require(type(value['revision']) is int and value['revision'] >= 0, 'invalid revision')
    require(value['mode'] in MODES, 'unknown mode')
    require(isinstance(value['brief'], str), 'brief must be text')
    for key in ('chat', 'refs', 'history'):
        require(isinstance(value[key], list), key + ' must be an array')
    for key in ('draft', 'settings'):
        require(isinstance(value[key], dict), key + ' must be an object')
    ids = set()
    for ref in value['refs']:
        require(isinstance(ref, dict) and 'id' in ref and 'asset_id' in ref, 'reference needs stable ids')
        rid = valid_id(ref['id'])
        valid_id(ref['asset_id'])
        require(rid not in ids, 'duplicate active ref id')
        ids.add(rid)
    data = canonical(value)
    require(len(data.encode('utf-8')) <= 4 * 1024 * 1024, 'production exceeds storage limit')
    return json.loads(data)


def atomic_write(path, value):
    data = canonical(value).encode('utf-8')
    fd, name = tempfile.mkstemp(prefix='.next-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


class Store:
    """File-per-production, CAS revision, exclusive writer lock, last-good backup.

    A crash can leave a lock. Never silently delete it; recover offline.
    Draft/settings/chat are opaque JSON envelopes in Phase 1, not full creative IR.
    """
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, pid, suffix='.json'):
        path = self.root / (valid_id(pid) + suffix)
        require(not path.is_symlink(), 'symlink rejected')
        return path

    @contextmanager
    def locked(self, pid):
        lock = self.path(pid, '.lock')
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            os.close(fd)
            yield
        finally:
            lock.unlink()

    def read(self, pid):
        result = validate(json.loads(self.path(pid).read_text(encoding='utf-8')))
        require(result['id'] == pid, 'production file id mismatch')
        return result

    def create(self, pid, mode):
        value = new_production(pid, mode)
        with self.locked(pid):
            path = self.path(pid)
            require(not path.exists(), 'production already exists')
            atomic_write(path, value)
        return value

    def duplicate(self, pid, new_id, expected_revision):
        valid_id(new_id)
        require(pid != new_id, 'duplicate must have new id')
        with self.locked(pid):
            value = self.read(pid)
            require(type(expected_revision) is int and value['revision'] == expected_revision, 'stale production')
        value['id'] = new_id
        value['revision'] = 0
        value['settings']['title'] = (str(value['settings'].get('title') or pid)[:100] + ' (copy)')
        value = validate(value)
        with self.locked(new_id):
            path = self.path(new_id)
            require(not path.exists(), 'production already exists')
            atomic_write(path, value)
        return value

    def save(self, value, expected_revision):
        value = validate(value)
        pid = value['id']
        with self.locked(pid):
            old = self.read(pid)
            require(type(expected_revision) is int and old['revision'] == expected_revision == value['revision'], 'stale production')
            require(old['mode'] == value['mode'], 'production mode is immutable')
            value['revision'] += 1
            atomic_write(self.path(pid, '.last-good.json'), old)
            atomic_write(self.path(pid), value)
            require(self.read(pid) == value, 'save readback failed')
        return value

    def restore(self, pid, expected_revision):
        old = validate(json.loads(self.path(pid, '.last-good.json').read_text(encoding='utf-8')))
        require(old['id'] == pid, 'backup id mismatch')
        old['revision'] = expected_revision
        return self.save(old, expected_revision)


def request_stamp(production, request_id):
    p = validate(production)
    return {'id': p['id'], 'revision': p['revision'], 'digest': digest(p), 'request_id': valid_id(request_id)}


def assert_current(production, stamp, request_id):
    require(request_stamp(production, request_id) == stamp, 'stale or cross-production response')
