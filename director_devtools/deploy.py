"""Guarded deployment from committed Director Git branches; no network writes."""
import argparse, hashlib, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

BASE = '30346682d65e2f364875279dc7b1e366273d9697'
ORIGIN = 'https://github.com/auy7179/ComfyUI-Hand-Tie-Clips-Director.git'
STATE = 'DIRECTOR_GIT_DEPLOY.json'
DEFAULT = r'C:\Pixaroma\ComfyUI-Easy-Install\ComfyUI\custom_nodes\ComfyUI-Hand-Tie-Clips-Director'

def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.PIPE)

def sha(data):
    return None if data is None else hashlib.sha256(data).hexdigest()

def read(path):
    return path.read_bytes() if path.is_file() else None

def equal(a, b):
    if a == b: return True
    if a is None or b is None or b'\0' in a or b'\0' in b: return False
    try: return a.decode('utf-8').replace('\r\n','\n') == b.decode('utf-8').replace('\r\n','\n')
    except UnicodeError: return False

def allowed(name):
    p = PurePosixPath(name)
    if any(x.startswith('.') or x == '__pycache__' for x in p.parts): return False
    if p.name in ('htc_llm.json', 'DIRECTOR_BUILD.json', STATE): return False
    if re.search(r'(?i)(?:^|[_-])(secret|credential|token|password|config|settings)(?:[_.-]|$)', p.name): return False
    if len(p.parts) == 1: return p.suffix == '.py' or name in ('DIRECTOR_VERSION.json','pyproject.toml')
    return p.parts[0] in ('js','director_legacy','htc_sandtie','prompt_pack') and p.suffix.lower() in ('.py','.js','.css','.json','.md','.txt','.html','.svg','.yaml','.yml')

def safe(root, name):
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name: raise ValueError('Unsafe path: '+name)
    out = root.joinpath(*p.parts)
    for x in (out, *out.parents):
        if x == root: break
        if x.is_symlink() or (hasattr(x,'is_junction') and x.is_junction()): raise ValueError('Link: '+str(x))
    if not out.resolve().is_relative_to(root): raise ValueError('Outside target: '+name)
    if out.exists() and not out.is_file(): raise ValueError('Not a file: '+name)
    return out

def write(path, data):
    if data is None:
        path.unlink(missing_ok=True); return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.director-')
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def blob(repo, rev, name):
    # A tree lookup distinguishes absent files from Git execution errors.
    entry = git(repo,'ls-tree','-z',rev,'--',name)
    if not entry: return None
    if not entry.startswith(b'100644 blob ') and not entry.startswith(b'100755 blob '): raise ValueError('Not regular Git file: '+name)
    return git(repo,'show',rev+':'+name)

def commit(repo, ref):
    return git(repo,'rev-parse','--verify',ref+'^{commit}').decode().strip()

def changed_names(repo, old, new):
    return set(filter(None,git(repo,'diff','--no-renames','--name-only','-z',old,new).decode('utf-8').split('\0')))

def managed_names(repo, old, new):
    # Validate unchanged Director-managed overlay paths too. Native baseline
    # files outside this set, private settings and data are not managed here.
    return sorted(changed_names(repo,BASE,old) | changed_names(repo,BASE,new) | changed_names(repo,old,new))

def inspect_managed(repo,target,old,new,initial=False):
    checked={}; changes={}; skipped=[]
    for name in managed_names(repo,old,new):
        if not allowed(name): skipped.append(name); continue
        before=read(safe(target,name)); expected=blob(repo,old,name); after=blob(repo,new,name)
        if name=='DIRECTOR_VERSION.json' and before is None and initial: expected=None
        if not equal(before,expected): raise ValueError('Local drift; no files changed: '+name)
        checked[name]=before
        if not equal(expected,after): changes[name]=(before,after)
    return checked,changes,skipped

def deploy(repo, target, branch, apply=False):
    sp = safe(target,STATE); old_state = read(sp)
    state = json.loads(old_state) if old_state else {}
    old = commit(repo,state.get('commit',BASE)); new = commit(repo,'refs/remotes/origin/'+branch)
    if not old_state:
        legacy = json.loads(safe(target,'DIRECTOR_BUILD.json').read_bytes())
        if legacy.get('workspace_update') != '0.2.3-beta4.1-hf1.2': raise ValueError('Initial target must be installed HF1.2')
    checked,changes,skipped=inspect_managed(repo,target,old,new,initial=not old_state)
    print('From',old,'\nTo  ',new,'\nManaged runtime files verified:',len(checked),'\nRuntime files to update:',len(changes),'\nExcluded:',', '.join(skipped) or '(none)')
    for name in changes: print(' ',name)
    if not apply: print('CHECK OK; no files changed'); return
    if old==new: print('Already at requested commit'); return
    if input('Close ComfyUI. Type DEPLOY to continue: ')!='DEPLOY': return
    backup_root=target.parent.parent/'director_studio_backups'/'git-deploy'
    backup_root.mkdir(parents=True,exist_ok=True)
    backup=Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-'),dir=backup_root))
    manifest={'target':str(target),'old':old,'new':new,'files':{}}
    for name,(before,after) in changes.items():
        manifest['files'][name]={'before':sha(before),'after':sha(after)}
        if before is not None: write(safe(backup,name),before)
    if old_state is not None: write(backup/'previous-state.json',old_state)
    next_state=json.dumps({'commit':new,'branch':branch,'backup':str(backup)},indent=2).encode()
    manifest['state_before']=sha(old_state); manifest['state_after']=sha(next_state)
    write(backup/'transaction.json',json.dumps(manifest,indent=2).encode())
    for name,before in checked.items():
        if read(safe(target,name))!=before: raise ValueError('Changed during deployment: '+name)
    try:
        for name,(_,after) in changes.items(): write(safe(target,name),after)
        for name,before in checked.items():
            expected=changes[name][1] if name in changes else before
            if read(safe(target,name))!=expected: raise ValueError('Deploy readback mismatch: '+name)
        write(sp,next_state)
    except BaseException:
        for name,(before,_) in changes.items(): write(safe(target,name),before)
        write(sp,old_state); raise
    print('DEPLOY OK. Backup:',backup,'\nRestart ComfyUI; Ctrl+Shift+R. Integration test required.')

def rollback(target):
    sp=safe(target,STATE); current=read(sp)
    if current is None: raise ValueError('No Git deployment to roll back')
    state=json.loads(current); backup=Path(state['backup']).resolve(); root=(target.parent.parent/'director_studio_backups'/'git-deploy').resolve()
    if not backup.is_relative_to(root): raise ValueError('Unexpected backup directory')
    m=json.loads((backup/'transaction.json').read_bytes()); prev=read(backup/'previous-state.json')
    if m['target']!=str(target) or m['new']!=state['commit'] or sha(current)!=m['state_after'] or sha(prev)!=m['state_before']: raise ValueError('Backup/state mismatch')
    changes={}
    for name,record in m['files'].items():
        if not allowed(name): raise ValueError('Protected path in backup')
        before=read(safe(backup,name)); after=read(safe(target,name))
        if sha(before)!=record['before'] or sha(after)!=record['after']: raise ValueError('Backup or installed file drift: '+name)
        changes[name]=(before,after)
    if input('Close ComfyUI. Type ROLLBACK to continue: ')!='ROLLBACK': return
    try:
        for name,(before,_) in changes.items(): write(safe(target,name),before)
        for name,(before,_) in changes.items():
            if read(safe(target,name))!=before: raise ValueError('Rollback readback mismatch: '+name)
        write(sp,prev)
    except BaseException:
        for name,(_,after) in changes.items(): write(safe(target,name),after)
        write(sp,current); raise
    print('ROLLBACK OK:',m['old'])

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['check','deploy','rollback']); p.add_argument('--branch',choices=['director-dev','director-stable','director-preview25-story-first','director-preview3-adaptive-timeline'],default='director-preview3-adaptive-timeline'); p.add_argument('--target',default=os.environ.get('DIRECTOR_TARGET',DEFAULT)); p.add_argument('--repo',default=str(Path(__file__).resolve().parent.parent)); a=p.parse_args()
    repo=Path(a.repo).resolve(); target=Path(a.target).resolve()
    if target.name.lower()!='comfyui-hand-tie-clips-director' or target.parent.name.lower()!='custom_nodes' or not (target/'DIRECTOR_BUILD.json').is_file() or target==repo or target.is_relative_to(repo) or repo.is_relative_to(target): raise ValueError('Select installed Director custom node, separate from Git checkout')
    if a.action=='rollback': rollback(target); return
    origin=git(repo,'remote','get-url','origin').decode().strip()
    if origin not in (ORIGIN,ORIGIN.removesuffix('.git'),'git@github.com:auy7179/ComfyUI-Hand-Tie-Clips-Director.git'): raise ValueError('Unexpected origin: '+origin)
    deploy(repo,target,a.branch,a.action=='deploy')

if __name__=='__main__':
    try: main()
    except Exception as e: print('STOP:',e,file=sys.stderr); sys.exit(1)
