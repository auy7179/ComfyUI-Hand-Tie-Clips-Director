"""Director Studio visual bank. Only relative paths inside ComfyUI input are accepted."""
import json, os, re, tempfile, threading, hashlib, shutil
from pathlib import Path

CATEGORIES = ('wardrobe','location','prop','product','pose','style','camera','lighting')
MODES = ('text','reference','hybrid')
IMAGE_EXTS = {'.png','.jpg','.jpeg','.webp','.bmp'}
LOCK = threading.RLock()

def image_path(value, input_dir):
    value = str(value or '').strip().replace('\\','/')
    if not value: return ''
    p = Path(value)
    if ':' in value or value.startswith('/') or any(x in ('..','.') for x in value.split('/')) or p.suffix.lower() not in IMAGE_EXTS:
        raise ValueError('Select a relative image path in ComfyUI/input.')
    base = Path(input_dir).resolve()
    full = (base / p).resolve()
    if not full.is_relative_to(base) or not full.is_file():
        raise ValueError('Image not found inside ComfyUI/input: '+value)
    return p.as_posix()

def validate_item(raw, input_dir):
    if not isinstance(raw,dict): raise ValueError('Expected a bank item.')
    ident = str(raw.get('id',''))
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',ident): raise ValueError('Invalid item ID.')
    name = str(raw.get('name','')).strip()
    category = raw.get('category','wardrobe'); mode=raw.get('mode','hybrid')
    if not name or len(name)>200 or category not in CATEGORIES or mode not in MODES: raise ValueError('Check name, category and mode.')
    rule = str(raw.get('rule','')).strip()
    if len(rule)>15000: raise ValueError('Rule must be at most 15,000 characters.')
    thumb=image_path(raw.get('thumbnail'),input_dir); ref=image_path(raw.get('reference'),input_dir)
    if mode in ('reference','hybrid') and not ref: raise ValueError('Reference or Hybrid mode requires an actual reference image.')
    if mode in ('text','hybrid') and not rule: raise ValueError('Text or Hybrid mode requires a rule.')
    owner=str(raw.get('owner','')).strip().lstrip('@')
    if owner and not re.fullmatch(r'[A-Za-z0-9_]{1,80}',owner): raise ValueError('Owner must be an @tag.')
    cast=raw.get('cast','any')
    if cast not in ('any','m','mm','f','ff','mf'): raise ValueError('Invalid cast.')
    tag=str(raw.get('tag') or ('ds_'+re.sub(r'[^A-Za-z0-9_]', '_', ident)[:55])).strip().lstrip('@')
    if not re.fullmatch(r'[A-Za-z0-9_]{1,64}',tag): raise ValueError('Tag must contain 1–64 English letters, digits or underscores.')
    description=str(raw.get('description','')).strip()
    if len(description)>15000: raise ValueError('Description too long.')
    return dict(id=ident,name=name,category=category,mode=mode,rule=rule,thumbnail=thumb,reference=ref,owner=owner,cast=cast,favorite=bool(raw.get('favorite',False)),tag=tag,description=description)

def native_reference(value, input_dir):
    """Convert a saved Bank path to a native, flat h3_refs filename without modifying originals."""
    rel=image_path(value,input_dir)
    if not rel: raise ValueError('Choose a reference image first.')
    base=Path(input_dir).resolve(); src=(base/rel).resolve(); destdir=base/'h3_refs'
    destdir.mkdir(exist_ok=True)
    if destdir.resolve().parent != base: raise ValueError('Unsafe h3_refs directory.')
    if src.parent == destdir.resolve(): return src.name
    # Verify actual image data; avoid overwriting existing native refs.
    from PIL import Image
    with Image.open(src) as im: im.verify()
    h=hashlib.sha256()
    with src.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    name='director_'+h.hexdigest()[:32]+src.suffix.lower(); dest=destdir/name
    with LOCK:
        if dest.is_symlink(): raise ValueError('Unsafe reference target.')
        if not dest.exists():
            fd,tmp=tempfile.mkstemp(dir=destdir,suffix='.tmp');os.close(fd)
            try:
                shutil.copyfile(src,tmp);os.replace(tmp,dest)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
        else:
            check=hashlib.sha256()
            with dest.open('rb') as f:
                for chunk in iter(lambda:f.read(1024*1024),b''): check.update(chunk)
            if check.digest()!=h.digest():raise ValueError('Reference filename collision; existing image preserved.')
    return name

class Bank:
    def __init__(self, path, input_dir): self.path=Path(path);self.input_dir=Path(input_dir)
    def read(self):
        if not self.path.exists():return {}
        data=json.loads(self.path.read_text(encoding='utf-8'))
        if not isinstance(data,dict):raise ValueError('Invalid bank file. Restore a backup; it will not be overwritten.')
        return data
    def mutate(self, req):
        with LOCK:
            data=self.read(); action=req.get('action')
            if action=='save':
                item=validate_item(req.get('item'),self.input_dir);data[item['id']]=item
            elif action=='delete':
                data.pop(str(req.get('id','')),None)
            elif action=='import':
                items=req.get('items')
                if not isinstance(items,dict) or len(items)>2000:raise ValueError('Invalid backup.')
                for raw in items.values():
                    item=validate_item(raw,self.input_dir);data.setdefault(item['id'],item)
            else:raise ValueError('Unknown bank action.')
            if len(data)>2000:raise ValueError('Bank limit: 2,000 items.')
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(dir=self.path.parent,suffix='.tmp')
            try:
                with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
                os.replace(tmp,self.path)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
            return data

def register():
    from aiohttp import web
    from server import PromptServer
    import folder_paths
    from urllib.parse import urlsplit
    bank=Bank(Path(folder_paths.get_user_directory())/'director_studio'/'visual_bank.json', folder_paths.get_input_directory())
    routes=PromptServer.instance.routes
    @routes.get('/h3_director/bank')
    async def bank_get(request):
        try:return web.json_response({'items':bank.read()})
        except Exception as exc:return web.json_response({'error':str(exc)},status=400)
    @routes.post('/h3_director/bank')
    async def bank_post(request):
        try:
            origin=request.headers.get('Origin','')
            if (origin and urlsplit(origin).netloc.lower()!=request.host.lower()) or request.headers.get('Sec-Fetch-Site')=='cross-site':raise ValueError('Cross-origin changes are not allowed.')
            if request.content_type!='application/json':raise ValueError('JSON required.')
            req=await request.json()
            if req.get('action')=='native_reference':
                return web.json_response({'file':native_reference(req.get('path'),bank.input_dir)})
            return web.json_response({'items':bank.mutate(req)})
        except Exception as exc:return web.json_response({'error':str(exc)},status=400)
