/* Compact library browser. Existing Native storage, explicit use/remove.
 * No private persistence, polling, automatic scheduling or asset deletion. */
import {LIBRARY_GROUPS,libraryRows,filterLibrary,readAssetPlan,ownerOptions,requiresOwner,buildAttach,buildDetach,itemStamp} from './asset_library_model.js';
import {transactNative} from './native_transaction.js';
const E=(t,cls='',text='')=>{const e=document.createElement(t);if(cls)e.className=cls;if(text)e.textContent=text;return e};
const B=(text,fn)=>{const b=E('button','h3e-btn',text);b.type='button';b.onclick=fn;return b};
const option=(v,t)=>{const o=E('option','',t);o.value=v;return o};
const label=t=>LIBRARY_GROUPS.find(([k])=>k===t)?.[1]||t;
const PAGE=48;
let current=null;
export function commitAssetChange(adapter,before,next){
 const expected={...before,ref_plan:next.raw};
 transactNative({read:adapter.read,before,expected,write:()=>adapter.write(next.raw),restore:old=>adapter.write(old.ref_plan)});
}
function style(){
 if(document.getElementById('director-asset-library-css'))return;
 const s=E('style');s.id='director-asset-library-css';s.textContent=`
.dal-dialog{width:min(1050px,94vw);max-height:88vh;overflow:auto;resize:both;box-sizing:border-box;background:var(--h3-panel,#253441);color:var(--h3-text,#eef1f6);border:1px solid var(--h3-border,#627789);border-radius:12px;padding:14px;font:13px system-ui}
.dal-dialog::backdrop{background:#0008}.dal-dialog button,.dal-dialog select,.dal-dialog input{color:inherit;background:var(--h3-sunken,#1c2936);border:1px solid var(--h3-border,#627789);border-radius:6px;padding:6px 9px}.dal-dialog button:disabled{opacity:.45;cursor:not-allowed}.dal-dialog button[aria-pressed=true]{outline:2px solid #91bbdf;background:#365771}
.dal-head,.dal-toolbar,.dal-cats,.dal-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.dal-head{justify-content:space-between;margin-bottom:8px}.dal-toolbar input{flex:1;min-width:100px}.dal-cats{margin:8px 0}.dal-status{padding:6px 0;overflow-wrap:anywhere}.dal-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(220px,33%);gap:10px;min-height:280px}.dal-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));align-content:start;gap:7px;max-height:52vh;overflow:auto;padding:3px}.dal-tile{display:flex;flex-direction:column;align-items:stretch;text-align:left;gap:3px;min-width:0;overflow-wrap:anywhere}.dal-tile img,.dal-thumb{width:100%;aspect-ratio:4/3;object-fit:contain;background:#15212c;border-radius:4px}.dal-tile small,.dal-detail small{font-size:11px;color:#c4d0da}.dal-detail{display:flex;flex-direction:column;gap:8px;padding:10px;border:1px solid var(--h3-border,#627789);border-radius:7px;min-width:0;overflow-wrap:anywhere}.dal-detail img{max-height:200px}.dal-description{white-space:pre-wrap;max-height:150px;overflow:auto}.dal-detail select{max-width:100%}.dal-actions{margin-top:8px}.dal-footer{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:8px}.dal-footer small{flex:1}.dal-tile[data-active=true]{border-color:#7db39d}.dal-tile[aria-pressed=true]{outline-color:#8ebce9}@media(max-width:650px){.dal-layout{grid-template-columns:1fr}.dal-grid{max-height:32vh}.dal-detail img{max-height:100px}}
`;document.head.append(s)
}
export function openAssetLibrary(adapter){
 if(current?.isConnected){current.focus();return}
 style();
 const d=E('dialog','dal-dialog'),head=E('div','dal-head'),status=E('div','dal-status'),cats=E('div','dal-cats'),toolbar=E('div','dal-toolbar'),layout=E('div','dal-layout'),grid=E('div','dal-grid'),detail=E('div','dal-detail'),footer=E('div','dal-footer');
 const search=E('input'),storage=E('select'),active=E('input'),activeLabel=E('label'),count=E('small'),preset=E('div','dal-actions');
 search.type='search';search.placeholder='ค้นหาชื่อ / @tag / description';search.setAttribute('aria-label','Search Asset Library');
 for(const [v,t] of [['all','ทุกไฟล์ / All'],['image','Image'],['refmod','RefMod']])storage.append(option(v,t));
 active.type='checkbox';activeLabel.append(active,document.createTextNode(' Active only'));
 const close=B('× Close',()=>d.close()),refresh=B('↻ Refresh',()=>void reload()),prev=B('‹',()=>{page--;draw()}),next=B('›',()=>{page++;draw()});
 head.append(E('strong','','Asset Library / คลังอ้างอิง'),close);toolbar.append(search,storage,activeLabel,refresh);layout.append(grid,detail);footer.append(prev,count,next);
 d.append(head,E('small','','Reference Bible + Asset Profiles · ใช้ใน REFS เท่านั้น ไม่ลบไฟล์จากคลัง'),toolbar,cats,status,layout,footer,preset);
 let items=[],rows=[],category='all',selected='',page=0,busy=false,seq=0;
 const controls=new Map();
 for(const [key,name] of LIBRARY_GROUPS){const b=B(name,()=>{category=key;page=0;selected='';draw()});controls.set(key,b);cats.append(b)}
 const thumb=(row)=>{const img=E('img');img.alt=row.name;img.loading='lazy';img.src=adapter.thumb(row.item);img.onerror=()=>{img.hidden=true};return img};
 function updateRows(){const plan=readAssetPlan(adapter.read().ref_plan).doc;rows=libraryRows(items,adapter.profile,plan);return plan}
 function setStatus(msg){status.textContent=msg}
 function draw(){
  if(!d.isConnected)return;
  let plan;try{plan=updateRows()}catch(e){grid.replaceChildren();detail.replaceChildren();setStatus(e.message);return}
  const found=filterLibrary(rows,{category,query:search.value,storage:storage.value,activeOnly:active.checked});const pages=Math.max(1,Math.ceil(found.length/PAGE));page=Math.max(0,Math.min(page,pages-1));
  for(const [k,b] of controls){b.textContent=label(k)+' '+rows.filter(r=>k==='all'||r.group===k).length;b.setAttribute('aria-pressed',String(category===k))}
  if(!found.some(r=>r.key===selected))selected='';
  grid.replaceChildren();
  for(const r of found.slice(page*PAGE,(page+1)*PAGE)){
   const b=B('',()=>{selected=r.key;draw()});b.className='dal-tile';b.dataset.active=String(!!r.active);b.setAttribute('aria-pressed',String(r.key===selected));
   b.append(thumb(r),E('strong','',r.name),E('small','','@'+r.tag+' · '+(r.source==='refmod'?'RefMod':'Image')),E('small','',(r.active?'✓ Active ('+r.active+') · ':'')+label(r.group)+(r.ambiguous?' · Duplicate':'')+(r.voice?' · Voice':'')));grid.append(b)
  }
  if(!found.length)grid.append(E('small','','ไม่พบ Asset ในหมวดนี้ / No matching assets'));
  prev.disabled=page===0;next.disabled=page>=pages-1;count.textContent=found.length+' assets · '+(page+1)+' / '+pages;
  detail.replaceChildren();
  const row=rows.find(r=>r.key===selected);
  if(!row){detail.append(E('strong','','เลือก Asset / Select an asset'),E('small','','ข้อมูลในคลังไม่ใช่ Active REFS จนกว่าจะกด Use.'));return}
  detail.append(thumb(row),E('strong','',row.name),E('small','','@'+row.tag+' · '+label(row.group)+' · '+row.source),E('small','',row.known?'Saved Asset Profile':'Native role / inferred type'),E('div','dal-description',row.description||'No saved description.'));
  const owner=E('select');owner.setAttribute('aria-label','Assigned to active character');
  if(requiresOwner(row.type)&&!row.active){
   owner.append(option('','เลือกตัวละคร / Select character'));for(const o of ownerOptions(plan,adapter.profile))owner.append(option(String(o.id),o.label));detail.append(owner);
  }else detail.append(E('small','',row.active?'Active in this workflow · edit binding and schedule in REFS.':row.type==='identity'?'Use creates a NEW unused Subject. Existing cast will not be replaced.':'Scene asset · no cast binding'));
  if(row.source==='refmod')detail.append(E('small','','RefMod layout, inherited audio and media slots are resolved by Native. Check voice and media in Hop Inspector.'));
  if(row.ambiguous||row.active>1)detail.append(E('small','','Multiple matching records/rows: manage the exact row in Native REFS.'));
  const actions=E('div','dal-actions'),edit=B('Edit profile / แก้ข้อมูล',()=>{if(!busy)adapter.edit(row.item,()=>{if(d.isConnected)void reload()})});
  const use=B(row.active?'Detach / ถอดจาก REFS':'Use in REFS / เพิ่ม',()=>void mutate(row,owner.value,!!row.active));use.disabled=busy||row.ambiguous||row.active>1||(!row.active&&row.type==='auto');
  edit.disabled=busy;actions.append(edit,use);detail.append(actions,E('small','','Use/Detach does not change shot.refs, library files or existing preset selections. Review current script and Hop Inspector.'));
 }
 async function reload(){
  if(busy)return;busy=true;const token=++seq;refresh.disabled=true;setStatus('Loading Native Reference Bible…');
  try{const data=await adapter.load();if(token!==seq||!d.isConnected)return;items=data;setStatus('Native library loaded · ไม่ได้เพิ่มลง REFS')}
  catch(e){if(token===seq&&d.isConnected){items=[];setStatus('Library load failed: '+e.message)}}
  finally{if(token===seq){busy=false;refresh.disabled=false;draw()}}
 }
 async function mutate(row,owner,remove){
  if(busy)return;
  let before;try{adapter.assertReady();before=adapter.read()}catch(e){setStatus(e.message);return}
  if(!adapter.confirm((remove?'Detach ':'Add ')+'@'+row.tag+' '+(remove?'from':'to')+' Active REFS?\nLibrary files remain unchanged. Native shot overrides are not rewritten.'))return;
  busy=true;const token=++seq;refresh.disabled=true;setStatus('Checking latest library and Native REFS…');draw();
  try{
   const data=await adapter.load();if(token!==seq||!d.isConnected)return;
   adapter.assertReady();
   const now=adapter.read();if(Object.keys(before).some(k=>before[k]!==now[k]))throw Error('Native plan changed; review again');
   const fresh=libraryRows(data,adapter.profile,readAssetPlan(now.ref_plan).doc).find(x=>x.key===row.key);
   if(!fresh||itemStamp(fresh)!==itemStamp(row)||fresh.active!==row.active)throw Error('Library asset changed; refresh and review again');
   const next=remove?buildDetach(now.ref_plan,fresh,now.shot_plan,[now.prompt,now.prompt_prefix,now.swap_script,now.swap_refs].join('\n'),adapter.profile):buildAttach(now.ref_plan,fresh,owner,adapter.profile);
   commitAssetChange(adapter,before,next);items=data;setStatus((remove?'Detached @':'Added @')+next.tag+' · Native REFS updated; review Hop schedule');
  }catch(e){if(d.isConnected)setStatus(String(e.message||e))}
  finally{if(token===seq){busy=false;refresh.disabled=false;draw()}}
 }
 search.oninput=storage.onchange=active.onchange=()=>{page=0;draw()};
 if(adapter.openPreset){for(const [k,t] of [['wardrobe','Wardrobe presets'],['pose','Pose presets'],['style','Style presets']])preset.append(B(t,()=>{if(!busy){d.close();adapter.openPreset(k)}}))}
 preset.append(B('STANDARD · Reference Bible',()=>{if(!busy){d.close();adapter.openBible()}}),B('RefMod Workbench',()=>{if(!busy){d.close();adapter.openRefmod()}}));
 for(const ev of ['pointerdown','mousedown','click','dblclick','wheel','keydown','keyup'])d.addEventListener(ev,e=>e.stopPropagation());
 d.addEventListener('close',()=>{seq++;d.remove();if(current===d)current=null},{once:true});document.body.append(d);current=d;d.showModal();void reload();
}
