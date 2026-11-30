import {referenceProfile} from './reference_compiler.js';
import {mountReferenceInspector} from './reference_inspector.js';
/* View-only REFS workspace. The native rail owns all data and callbacks. */
const ROLE_GROUP={identity:'cast',wardrobe:'wardrobe',bodyshape:'wardrobe',pose_motion:'wardrobe',background:'scene',product:'objects',prop:'objects',helper:'objects',style:'other',generic:'other',auto:'other'};
export const GROUPS=[['all','ทั้งหมด / All'],['cast','ตัวละคร / Cast'],['wardrobe','ชุดและท่าทาง / Wardrobe'],['scene','สถานที่ / Location'],['objects','สินค้าและอุปกรณ์ / Objects'],['other','อื่น ๆ / Other']];
export function describeRefs(plan,profileFor=()=>({})){
 const refs=Array.isArray(plan)?plan:plan?.refs;
 if(!Array.isArray(refs))return [];
 const subjects=Array.isArray(plan)?{}:plan.subjects||{};
 const list=refs.map((r,index)=>{
  const p=referenceProfile(r,profileFor(r)||{}),type=Object.hasOwn(ROLE_GROUP,p.type)?p.type:'auto',tag=String(r.tag||'').replace(/^@/,'');
  return {index,tag,name:String(p.name||tag||'New reference'),type,group:ROLE_GROUP[type],subject:r.subject==null?null:String(r.subject),file:String(r.file||''),source:r.source==='refmod'?'RefMod':'Still',voice:!!(r.voice||p.voice),audioOnly:!!(!r.file&&r.voice),known:!!p.profileKnown,shots:Array.isArray(r.shots)?r.shots.slice():null};
 });
 const owners=new Map();for(const r of list)if(r.type==='identity'&&r.subject!==null&&!owners.has(r.subject))owners.set(r.subject,r.name);
 return list.map(r=>{const s=subjects[r.subject],name=typeof s==='string'?s:s?.name;return {...r,owner:r.subject===null?'':String(name||owners.get(r.subject)||'Subject '+r.subject),schedule:r.shots?.length?'Hop '+r.shots.join(', '):'Native default / ตามกฎ Native'}});
}
export function matchesRef(r,group='all',subject='all',query=''){
 const q=String(query).trim().toLowerCase();
 return (group==='all'||r.group===group)&&(subject==='all'||(subject==='scene'?r.subject===null:r.subject===subject))&&(!q||[r.tag,r.name,r.owner,r.file,r.type].some(x=>String(x).toLowerCase().includes(q)));
}
export function groupCounts(rows){return Object.fromEntries(GROUPS.map(([k])=>[k,rows.filter(r=>k==='all'||r.group===k).length]))}
const states=new WeakMap(),mounted=new WeakMap();
function stateFor(node){let s=states.get(node);if(!s){s={group:'all',subject:'all',query:'',advanced:new Set(),subjectOpen:new Set()};states.set(node,s)}return s}
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function btn(text,fn,cls='h3e-btn'){const b=el('button',cls,text);b.type='button';b.onclick=fn;return b}
function txt(e,t){if(e.textContent!==t)e.textContent=t}
function attr(e,k,v){if(e.getAttribute(k)!==v)e.setAttribute(k,v)}
function style(){
 if(document.getElementById('director301-refs-css'))return;
 const s=el('style');s.id='director301-refs-css';s.textContent=`
.d301-ref-workspace{display:flex;flex-direction:column;gap:7px;padding:9px 10px;margin:6px 0;border:1px solid var(--h3-border,#536779);border-radius:9px;background:var(--h3-sunken,#20313f);min-width:0}
.d301-filterbar,.d301-filter-inputs{display:flex;flex-wrap:wrap;gap:5px;align-items:center}.d301-filterbar button{font-size:11px;white-space:normal;max-width:100%}.d301-filterbar button[aria-pressed=true]{outline:1px solid var(--h3-accent,#a2c7e9);background:#365b79!important}.d301-filter-inputs input,.d301-filter-inputs select{flex:1 1 125px;min-width:0}.d301-ref-workspace small,.d301-ref-summary small{color:var(--h3-muted,#b9c8d6);font-size:11px;overflow-wrap:anywhere}
.h3e-ref.d20-ref-card.d301-ref-filtered,.h3e-subject.d301-ref-filtered{display:none!important}
.h3e-ref.d20-ref-card.d301-ref-card{container-type:inline-size;gap:7px!important;padding:9px 10px!important;align-items:start!important}
.d301-ref-card>.d20-ref-head{cursor:pointer;min-height:22px;order:-10;border:0!important;overflow-wrap:anywhere;padding-bottom:0!important}
.d301-ref-card>.d20-ref-head:focus-visible{outline:1px solid var(--h3-accent,#80bfff)}
.d301-ref-card>.d301-ref-summary,.h3e-ref.d20-ref-card.d301-ref-card.d21-collapsed>.d301-ref-summary{display:flex!important;grid-column:1/-1!important;order:-9;align-items:center;gap:9px;padding:3px 0 6px;min-width:0}
.d301-ref-summary img{flex:none;width:48px;height:48px;object-fit:contain;border-radius:5px;background:var(--h3-sunken,#20313f)}.d301-ref-summary img[hidden],.d301-ref-card:not(.d21-collapsed) .d301-ref-summary img{display:none!important}
.d301-ref-summary>div{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;overflow-wrap:anywhere}.d301-ref-summary .d301-ref-schedule{font-weight:600;color:var(--h3-text,#e5edf5)}
.d301-ref-card.d21-collapsed{row-gap:2px!important}.d301-ref-card.d21-collapsed>.d301-ref-summary{padding-bottom:0}
.d301-ref-card>.d21-file{order:-8}.d301-ref-card>.d21-ordinal{order:-7}.d301-ref-card>.d21-tag{order:-6}.d301-ref-card>.d21-source{order:-5}
.d301-ref-card>.d21-subject{order:-4;grid-column:span 3!important}.d301-ref-card>.d21-ret{order:-3;grid-column:span 3!important}.d301-ref-card>.h3e-hopbar{order:-2}.d301-ref-card>.h3e-desc{order:-1}
.d301-ref-card>.d301-advanced{grid-column:1/-1!important;text-align:left;order:3}
.d301-ref-card:not(.d301-advanced-open)>.d21-mp,.d301-ref-card:not(.d301-advanced-open)>.d21-curve{display:none!important}
.d301-ref-card>.d21-mp,.d301-ref-card>.d21-curve{order:4;grid-column:span 3!important}
.d301-ref-card>.h3e-refmod-drawer{order:5}.d301-ref-card>details{order:6}.d301-ref-card>.h3e-hopbar{overflow:auto;min-width:0}.d301-ref-card .h3e-slot{flex-wrap:wrap}.d301-ref-card .h3e-slot select{flex:1 1 110px;max-width:100%;min-width:0}
.h3e-subject.d301-subject-folded>:not(.d301-subject-toggle){display:none!important}.h3e-subject>.d301-subject-toggle{flex:1 1 100%;text-align:left;white-space:normal;overflow-wrap:anywhere}
@container (max-width:300px){.d301-ref-card>.d21-field{grid-column:1/-1!important}}
`;document.head.append(s)
}
function summarize(row,r,state){
 row.classList.add('d301-ref-card');
 let ui=row.querySelector(':scope > .d301-ref-summary');
 if(!ui){ui=el('div','d301-ref-summary');const thumb=el('img');thumb.alt='';thumb.hidden=true;thumb.addEventListener('error',()=>{thumb.hidden=true});const stack=el('div');stack.append(el('strong','d301-ref-name'),el('small','d301-ref-meta'),el('small','d301-ref-schedule'));ui.append(thumb,stack);row.append(ui)}
 const src=row.querySelector('.d21-file img,.h3e-refmod-slot img')?.getAttribute('src')||'',thumb=ui.querySelector('img');
 if(src&&thumb.getAttribute('src')!==src){thumb.hidden=false;thumb.setAttribute('src',src)}else if(!src){if(!thumb.hidden)thumb.hidden=true;if(thumb.hasAttribute('src'))thumb.removeAttribute('src')}
 txt(ui.querySelector('.d301-ref-name'),'@'+(r.tag||'—')+(r.name!==r.tag?' · '+r.name:''));
 txt(ui.querySelector('.d301-ref-meta'),[r.source,r.subject===null?'Scene / ไม่ผูกตัวละคร':r.type==='identity'?'Subject '+r.subject+' · '+r.owner:'Assigned to / ผูกกับ '+r.owner,r.voice?'Voice metadata / ข้อมูลเสียง':'',!r.known?'ประเภทจาก Native / inferred role':'',r.audioOnly?'Audio only / เสียงเท่านั้น':!r.file?'ไม่มีภาพที่เลือก / No image selected':''].filter(Boolean).join(' · '));
 txt(ui.querySelector('.d301-ref-schedule'),r.schedule);
 attr(ui,'title','Register schedule only, not effective shot.refs. Voice configured does not mean attached.');
 const key=r.tag+'|'+r.file;let adv=row.querySelector(':scope > .d301-advanced');
 if(!adv){adv=btn('',()=>{},'h3e-btn d301-advanced');row.append(adv)}
 const update=()=>{const open=state.advanced.has(key);row.classList.toggle('d301-advanced-open',open);txt(adv,(open?'▾ ':'▸ ')+'Advanced / ค่าภาพและ RefMod');attr(adv,'aria-expanded',String(open))};
 adv.onclick=()=>{state.advanced.has(key)?state.advanced.delete(key):state.advanced.add(key);update()};update();
 const header=row.querySelector(':scope > .d20-ref-head'),toggle=row.querySelector(':scope > .d21-collapse');
 if(header&&toggle&&!header.dataset.d301Toggle){header.dataset.d301Toggle='1';header.tabIndex=0;header.setAttribute('role','button');const flip=()=>{toggle.click();attr(header,'aria-expanded',String(!row.classList.contains('d21-collapsed')))};header.onclick=flip;header.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();flip()}}}
 if(header&&toggle)attr(header,'aria-expanded',String(!row.classList.contains('d21-collapsed')));
}
export function mountRefWorkspace(rail,node,plan,profileFor,fetcher,openLibrary){
 if(!rail||!node||!Array.isArray(Array.isArray(plan)?plan:plan?.refs))return;
 const state=stateFor(node),rows=describeRefs(plan,profileFor),counts=groupCounts(rows),native=[...rail.querySelectorAll(':scope > .h3e-ref')];
 if(native.length!==rows.length||native.some((r,i)=>r.querySelector('.h3e-tag')?.value?.replace(/^@/,'').trim()!==rows[i].tag)){for(const r of native)r.classList.remove('d301-ref-filtered');return}
 style();let ui=mounted.get(rail);
 if(!ui?.root.isConnected){
  const root=el('div','d301-ref-workspace'),filters=el('div','d301-filterbar'),inputs=el('div','d301-filter-inputs'),query=el('input','h3e-input'),subject=el('select','h3e-select'),status=el('small');
  query.type='search';query.placeholder='ค้นหา tag, ชื่อ, ไฟล์ / Search';query.value=state.query;query.setAttribute('aria-label','Search references');subject.setAttribute('aria-label','Filter by subject');
  inputs.append(query,subject,btn('Reset / ล้างตัวกรอง',()=>{state.group='all';state.subject='all';state.query='';query.value='';subject.value='all';ui.update()}));const header=el('div','d301-filterbar');header.append(el('strong','','Active REFS / อ้างอิงงานปัจจุบัน'));const library=btn('▦ Asset Library / คลัง',()=>ui.openLibrary?.());header.append(library);root.append(header,el('small','','คลังเก็บแยกจากงานนี้ · RefMod = เครื่องมือสร้างและ Bake'),filters,inputs,status,el('small','','Hop ที่แสดงคือ REFS schedule · shot.refs และโหมด Native อาจมีผลเหนือกว่า'));rail.prepend(root);
  ui={root,subject,status,library,buttons:new Map(),sig:null,update:()=>{},openLibrary};mounted.set(rail,ui);
  for(const [key,label] of GROUPS){const b=btn(label,()=>{state.group=key;ui.update()});ui.buttons.set(key,b);filters.append(b)}
  query.oninput=()=>{state.query=query.value;ui.update()};subject.onchange=()=>{state.subject=subject.value;ui.update()}
 }
 ui.openLibrary=openLibrary;ui.library.disabled=typeof openLibrary!=='function';
 const subjects=[...new Map(rows.filter(r=>r.subject!==null).map(r=>[r.subject,r.owner])).entries()].sort((a,b)=>Number(a[0])-Number(b[0])),sig=JSON.stringify(subjects);
 if(ui.sig!==sig){if(!['all','scene'].includes(state.subject)&&!subjects.some(([id])=>id===state.subject))state.subject='all';ui.subject.replaceChildren();for(const [key,label] of [['all','ทุกตัวละคร / All subjects'],...subjects.map(([id,n])=>[id,'S'+id+' · '+n]),['scene','ไม่ผูกตัวละคร / Scene assets']]){const o=el('option','',label);o.value=key;ui.subject.append(o)}ui.subject.value=state.subject;ui.sig=sig}
 ui.update=()=>{
  for(const [key,label] of GROUPS){const b=ui.buttons.get(key);txt(b,label+' '+counts[key]);attr(b,'aria-pressed',String(state.group===key))}
  let shown=0;
  for(const [i,row] of native.entries()){const r=rows[i],keep=matchesRef(r,state.group,state.subject,state.query)||row.classList.contains('h3e-bad')||!r.file;row.classList.toggle('d301-ref-filtered',!keep);if(keep)shown++;summarize(row,r,state)}
  for(const box of rail.querySelectorAll(':scope > .h3e-subject')){
   const id=box.querySelector('.h3e-subj-badge')?.textContent.match(/\d+/)?.[0];if(!id)continue;
   let b=box.querySelector(':scope > .d301-subject-toggle');if(!b){b=btn('',()=>{},'h3e-btn d301-subject-toggle');box.prepend(b)}
   const owned=rows.filter(r=>r.subject===id),owner=owned[0]?.owner||'Subject '+id;
   const update=()=>{const open=state.subjectOpen.has(id);box.classList.toggle('d301-subject-folded',!open);txt(b,(open?'▾ ':'▸ ')+'Subject '+id+' · '+owner+' · '+owned.length+' linked refs · Continuity / ความต่อเนื่อง');attr(b,'aria-expanded',String(open))};
   b.onclick=()=>{state.subjectOpen.has(id)?state.subjectOpen.delete(id):state.subjectOpen.add(id);update()};update();
   box.classList.toggle('d301-ref-filtered',!(state.subject==='all'||state.subject===id)||['scene','objects','other'].includes(state.group));
  }
  txt(ui.status,'แสดง '+shown+' / '+rows.length+' references · รายการไม่มีภาพหรือมีข้อผิดพลาดยังแสดงไว้');
 };ui.update();
 mountReferenceInspector(ui.root,node,profileFor,fetcher);
}
