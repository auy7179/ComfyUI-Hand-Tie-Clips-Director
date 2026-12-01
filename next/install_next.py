"""Separate NEXT install/check/rollback. Does not write legacy or production data."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

NAME = 'H3-Director-Studio-NEXT'
SOURCE = Path(__file__).resolve().parent / NAME
MANIFEST = 'INSTALL_MANIFEST.json'
LEGACY_FILES = {'__init__.py','foundation.py','bridge.py','studio_api.py','NEXT_VERSION.json','LICENSE','web/studio.js','web/studio.css'}

PREVIEW_FILES = LEGACY_FILES | {'creative.py'}
FILES = PREVIEW_FILES | {'writer_contract.py','native_trial.py'}
PREVIEW_VERSION = '0.2.0-dev-first-production-preview'
INTEGRATION_VERSION = '0.2.1-dev-first-render-integration'
LEGACY_VERSIONS = {'0.1.1-dev-interactive-shell-p2','0.1.2-dev-assets-p3a','0.1.3-dev-visual-refs-p3b','0.1.4-dev-unified-assets-p3c','0.1.5-dev-native-planning-p3d'}

# Optional source-only files from known P1/P2/P3A packages. Never copied into runtime.
INSTALLER_REV = "021-INTEGRATION"
KNOWN_EXTRAS = {
    "README_TH.md": [
        "120fec0ceebba938ba1648efeedf3d8f86edf736a79e4543289ffbda8f72565e",
        "972b53faee92e9b25c89086703f1124ceeb43c13d375e6fbc76c8550cbfdbc9a",
        "c84992284438d64d088c170b2d289301f3fa5e0f0a2160ac36e1f2e06e4775ea",
        "5479d235b80c4cfed0cd586bf8ffd8e41948e4d73ee11ab56157600958ce37bf",
        "aa525d826d5c34a3568b1ef0764bef68e339f020d13facec7999d8d35b366524",
        "ad6c469371acfdc8fba457c9b0ef532f4de1683cf0f3b4b518457cb130b4cf97",
        "017db489ae8c9f77f375533cbc31d13212403976dad5824b092f3a3143c44900"
    ],
    "probe_native.py": [
        "5235aee4dfc9f10b2f6d88eff2c4cd1df1248e24c19159acc102342d457f46bf"
    ],
    "tests/browser_smoke.py": [
        "1494d0f6d20e8b9340c8506116a6899a4e4175f0acf88be2a0757bc40c8e0b03",
        "9cd9400f03254ca00d3754eca249f9c0b4058f1df61922358911adf4905f92ee"
    ],
    "tests/test_foundation.py": [
        "84234c332c3e6dd36c52263ace827899ddf36f472e7ab0b736951af39ba8f553"
    ],
    "tests/test_library.py": [
        "f0aae3de27074a18d2fd21c335643e744fb597acb9d07ecfb29abd40d7701d48",
        "4552883115999c0ee2c29239b9d6a1fe68c865bd299ada1a69541cf4e3510cc2",
        "10e48d9f7f4973fa1e99bbdaeb1363ec984bfa5953cec1f5d10e8c8da11a4dcb",
        "c72c53daf0e03976fc2e918ecf5b5a16f171e8811b68c4243b345469ab5f89e1"
    ],
    "tests/test_studio_api.py": [
        "d7dded56a556dffafbbe7aa1387568d0607e2f069dc69175ad647fd626e8736a"
    ],
    "tests/test_creative.py": ["966d5f6e6c8e32677b5389c73fff804ae9d09c80e61d41028a877db8be919dfe"],
    "tests/browser_grid_fixture.py": [
        "6fa3a69fb9320c2652d0f8313539fe2d1360267408616ebe5ef53da25c07b853",
        "9c428eef8a315166a7cfef1cc3fa1e7dc9891385888b94434b348879bc7b22df",
        "f19e318a551e20d68db7e6b840601f7eed2dbe56847234854fe880166d2d59eb",
        "a5f511b674735c31bd092662d167a4eca65fea862efdc682f496cc9bc0c99e83"
    ]
}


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
    version=m['version']
    require(version in LEGACY_VERSIONS|{PREVIEW_VERSION,INTEGRATION_VERSION}, 'Unsupported manifest version')
    expected_files = LEGACY_FILES if version in LEGACY_VERSIONS else PREVIEW_FILES if version == PREVIEW_VERSION else FILES
    require(set(m['files']) == expected_files, 'Unexpected manifest file set')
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
                if rel.as_posix() not in expected_files|{MANIFEST}:
                    allowed = KNOWN_EXTRAS.get(rel.as_posix())
                    require(allowed is not None, 'Unexpected installed file: '+str(rel))
                    require(p.stat().st_size <= 1024*1024, 'Oversized known extra: '+str(rel))
                    actual = hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
                    require(actual in allowed, 'Modified source-only file: '+str(rel))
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
    print('Installer:',INSTALLER_REV);print('NEXT source:',m['version']);print('NEXT installed:',current['version'] if current else 'not installed');print('Target:',target)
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
        for rel in sorted(set(m['files'])|{MANIFEST}):
            dst=stage/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/rel,dst)
        verify(stage,True)
        if m['version']==INTEGRATION_VERSION:
            # Run the integration fixture on exactly the staged runtime, before replacing any files.
            test=source/'tests'/'test_first_render_integration.py'
            require(test.is_file() and not test.is_symlink(), 'Integration regression fixture missing; pull the complete next directory')
            tdir=stage/'tests';tdir.mkdir()
            try:
                shutil.copyfile(test,tdir/test.name)
                for rel in m['files']:
                    if rel.endswith('.py'):compile((stage/rel).read_bytes(),rel,'exec')
                subprocess.run([sys.executable,'-I','-B',str(tdir/test.name),'-v'],check=True)
                node=shutil.which('node')
                if node:
                    tmp=stage/'studio.syntax.mjs';tmp.write_bytes((stage/'web/studio.js').read_bytes())
                    try:subprocess.run([node,'--check',str(tmp)],check=True)
                    finally:tmp.unlink()
            finally:shutil.rmtree(tdir)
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
    except (RuntimeError,OSError,ValueError,KeyError,subprocess.CalledProcessError) as e:
        print('STOP:',e);raise SystemExit(1)

if __name__=='__main__':main()
