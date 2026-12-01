"""Separate NEXT install/check/rollback. Does not write legacy or production data."""
import argparse
import hashlib
import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path

NAME = 'H3-Director-Studio-NEXT'
SOURCE = Path(__file__).resolve().parent / NAME
MANIFEST = 'INSTALL_MANIFEST.json'
FILES = {'__init__.py','foundation.py','bridge.py','studio_api.py','NEXT_VERSION.json','LICENSE','web/studio.js','web/studio.css'}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path, data):
    fd, name = tempfile.mkstemp(prefix='.next-install-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            json.dump(data, out, indent=2)
            out.flush(); os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def verify(path, strict=False):
    require(path.is_dir() and not path.is_symlink(), 'Invalid package directory: '+str(path))
    mf = path / MANIFEST
    require(mf.is_file() and not mf.is_symlink(), 'Managed manifest missing: '+str(path))
    m = json.loads(mf.read_text(encoding='utf-8'))
    require(set(m['files']) == FILES, 'Unexpected manifest file set')
    for rel, expected in m['files'].items():
        p = path / rel
        require(p.is_file() and not p.is_symlink() and not any(x.is_symlink() for x in p.parents if x != path.parent), 'Missing or unsafe file: '+rel)
        require(sha(p)==expected, 'File drift: '+rel)
    v=json.loads((path/'NEXT_VERSION.json').read_text(encoding='utf-8'))
    require(v['version']==m['version'] and v['queue_enabled'] is False, 'Version/queue mismatch')
    if strict:
        for p in path.rglob('*'):
            require(not p.is_symlink(), 'Symlink in target')
            rel=p.relative_to(path)
            if p.is_file() and '__pycache__' not in rel.parts:
                require(rel.as_posix() in FILES|{MANIFEST}, 'Unexpected installed file: '+str(rel))
    return m


def roots(comfy):
    root=Path(comfy).expanduser().resolve(); require((root/'main.py').is_file() and (root/'custom_nodes').is_dir(), 'Select the ComfyUI folder containing main.py and custom_nodes')
    require(not (root/'custom_nodes').is_symlink(), 'Symlinked custom_nodes not supported by this installer')
    target=root/'custom_nodes'/NAME
    backup=root/'user'/'director_next_install_backups'
    require(not target.is_symlink() and not backup.is_symlink() and not backup.parent.is_symlink(), 'Unsafe install/backup path')
    return target,backup


def check(root, source=SOURCE):
    target,backup=roots(root);m=verify(source)
    current=verify(target,True) if target.exists() else None
    print('NEXT source:',m['version']);print('NEXT installed:',current['version'] if current else 'not installed');print('Target:',target)
    print('CHECK OK (NEXT only; not a ComfyUI runtime test)')
    return target,backup,m,current


def deploy(root, source=SOURCE):
    target,backup,m,current=check(root,source)
    backup.mkdir(parents=True,exist_ok=True)
    # Staging and archives live outside custom_nodes so no duplicate node imports.
    stage=backup/('stage-'+uuid.uuid4().hex);stage.mkdir()
    old=backup/('prior-'+uuid.uuid4().hex) if current else None
    installed=False;moved=False
    try:
        for rel in sorted(FILES|{MANIFEST}):
            dst=stage/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/rel,dst)
        verify(stage,True)
        if current:
            require(verify(target,True)==current,'Target changed during deploy')
            os.replace(target,old);moved=True
        else:
            require(not target.exists(),'Target appeared during deploy')
        os.replace(stage,target);installed=True
        verify(target,True)
        atomic_json(backup/'latest.json',{'installed':m,'prior':old.name if old else None,'prior_manifest':current})
    except BaseException:
        if installed: os.replace(target,backup/('failed-'+uuid.uuid4().hex))
        if moved: os.replace(old,target)
        raise
    finally:
        if stage.exists():shutil.rmtree(stage)
    print('DEPLOY OK. Restart ComfyUI, then Ctrl+Shift+R. Production files unchanged.')


def rollback(root):
    target,backup=roots(root);state=backup/'latest.json'
    require(state.is_file() and not state.is_symlink(),'No managed rollback checkpoint')
    data=json.loads(state.read_text(encoding='utf-8'));require(verify(target,True)==data['installed'],'Installed version drift: rollback refused')
    old=None
    if data['prior']:
        name=data['prior'];require(isinstance(name,str) and name.startswith('prior-') and len(name)==38 and all(c in '0123456789abcdef' for c in name[6:]),'Unsafe backup pointer')
        old=backup/name;require(verify(old,True)==data['prior_manifest'],'Backup mismatch')
    archived=backup/('rolled-back-'+uuid.uuid4().hex);os.replace(target,archived)
    restored=False
    try:
        if old: os.replace(old,target);restored=True;verify(target,True)
        os.replace(state,backup/('used-'+uuid.uuid4().hex+'.json'))
    except BaseException:
        if restored:os.replace(target,old)
        os.replace(archived,target);raise
    print('ROLLBACK OK. Previous install restored (or first install removed). Production files preserved.')


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['check','deploy','rollback']);p.add_argument('--comfy',required=True);a=p.parse_args()
    try:
        if a.action=='check':check(a.comfy)
        elif a.action=='deploy':
            check(a.comfy)
            if input('Close ComfyUI first. Type DEPLOY to install NEXT only: ')!='DEPLOY':return
            deploy(a.comfy)
        else:
            if input('Close ComfyUI first. Type ROLLBACK to restore NEXT only: ')!='ROLLBACK':return
            rollback(a.comfy)
    except (RuntimeError,OSError,ValueError,KeyError) as e:
        print('STOP:',e);raise SystemExit(1)

if __name__=='__main__':main()
