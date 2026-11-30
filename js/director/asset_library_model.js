/* A view of existing Bible + profiles, not a second persistent asset store. */
import {referenceProfile,compileReferenceFacts} from './reference_compiler.js';
const str=x=>String(x??'').trim();
const clone=x=>JSON.parse(JSON.stringify(x));
const tag=x=>str(x).replace(/^@+/,'');
const source=x=>x.source==='refmod'?'refmod':'image';
export function assetKey(x){const s=source(x);return s+':'+str(x.file).replaceAll('\\','/').replace(s==='refmod'?/\.safetensors$/i:/$^/,'').toLowerCase()}
export const LIBRARY_GROUPS=[['all','ทั้งหมด / All'],['identity','ตัวละคร / Cast'],['wardrobe','ชุด / Wardrobe'],['background','สถานที่ / Locations'],['prop','พร็อพ / Props'],['product','สินค้า / Products'],['pose_motion','ท่าทาง / Poses'],['bodyshape','รูปร่าง / Body'],['style','สไตล์ / Style'],['other','อื่น ๆ / Other']];
const group=t=>LIBRARY_GROUPS.some(([k])=>k===t)?t:'other';
export function libraryRows(items,profileFor=()=>({}),plan={refs:[]}){
 const active=Array.isArray(plan)?plan:plan?.refs||[],counts=new Map(),seen=new Map();
 for(const r of active)if(r.file){const k=assetKey(r);counts.set(k,(counts.get(k)||0)+1)}
 for(const it of items||[]){
  if(!it||!str(it.file))continue;
  const key=assetKey(it),p=referenceProfile(it,profileFor(it)||{});
  if(seen.has(key)){seen.get(key).ambiguous=true;continue}
  seen.set(key,{key,item:it,type:p.type,group:group(p.type),name:str(p.name)||str(it.name)||tag(it.tag)||str(it.file),tag:tag(it.tag),source:source(it),description:String(it.desc||''),voice:!!(it.voice||p.voice),known:!!p.profileKnown,active:counts.get(key)||0,ambiguous:false});
 }
 return [...seen.values()];
}
export function filterLibrary(rows,{category='all',query='',storage='all',activeOnly=false}={}){
 const words=str(query).toLowerCase().split(/\s+/).filter(Boolean);
 return rows.filter(r=>(category==='all'||r.group===category)&&(storage==='all'||r.source===storage)&&(!activeOnly||r.active>0)&&words.every(w=>[r.name,r.tag,r.item.file,r.description,r.type].join(' ').toLowerCase().includes(w)));
}
export function readAssetPlan(raw){
 let doc=typeof raw==='string'?(raw.trim()?JSON.parse(raw):{refs:[],subjects:{}}):clone(raw);
 if(!doc||typeof doc!=='object')throw Error('Invalid Native REFS JSON');
 const legacy=Array.isArray(doc);
 if(legacy)doc={refs:doc,subjects:{}};
 if(!Array.isArray(doc.refs)||doc.subjects!=null&&(typeof doc.subjects!=='object'||Array.isArray(doc.subjects)))throw Error('Invalid Native REFS structure');
 doc.subjects??={};
 const tags=new Set();
 for(const r of doc.refs){if(!r||typeof r!=='object'||Array.isArray(r)||!tag(r.tag)||tags.has(tag(r.tag)))throw Error('Resolve invalid or duplicate REFS tags first');tags.add(tag(r.tag))}
 return {doc,legacy};
}
export function ownerOptions(plan,profileFor){
 const {doc}=readAssetPlan(plan);
 return compileReferenceFacts(doc,profileFor).subjects.map(s=>({id:s.subject,label:'S'+s.subject+' · '+(s.name||'@'+s.identityTags[0]),name:s.name||'Subject '+s.subject}));
}
const dependent=t=>['wardrobe','bodyshape','pose_motion'].includes(t);
export function requiresOwner(t){return dependent(t)}
function output(doc,legacy){return JSON.stringify(legacy?doc.refs:doc)}
export function buildAttach(raw,row,owner,profileFor=()=>({})){
 const {doc,legacy}=readAssetPlan(raw),it=row.item,t=row.type;
 if(row.ambiguous)throw Error('Duplicate library records; resolve in Reference Bible');
 if(!['identity','wardrobe','bodyshape','pose_motion','background','product','prop','style','helper','generic'].includes(t))throw Error('Set an explicit Asset Profile type first');
 if(doc.refs.some(r=>r.file&&assetKey(r)===row.key))throw Error('Already active. Edit exact row in REFS.');
 if(doc.refs.length>=9)throw Error('Native register limit: 9 rows. Remove unused rows in REFS.');
 const id=tag(it.tag);if(!/^[A-Za-z0-9_][A-Za-z0-9_-]{0,63}$/.test(id)||doc.refs.some(r=>tag(r.tag)===id))throw Error('Missing or duplicate @tag; edit in Reference Bible');
 const file=str(it.file);if(!file||source(it)==='image'&&(/[\\/]/.test(file)||file==='.'||file==='..')||source(it)==='refmod'&&(/^[\\/]/.test(file)||file.replaceAll('\\','/').split('/').some(p=>!p||p==='..'||p==='.')))throw Error('Invalid Native file');
 let subject=null;
 if(t==='identity'){
  if(legacy)throw Error('Open and save legacy REFS in Native editor before adding character metadata.');
  const used=new Set([...doc.refs.map(r=>Number(r.subject)),...Object.keys(doc.subjects).map(Number)]);
  subject=Array.from({length:9},(_,i)=>i+1).find(n=>!used.has(n));
  if(!subject)throw Error('No unused Subject slot');
  doc.subjects[String(subject)]={name:String(it.char_name||row.name||id),locked:String(it.locked||''),context:String(it.context||'')};
 }else if(dependent(t)){
  const selected=ownerOptions(doc,profileFor).find(s=>String(s.id)===String(owner));
  if(!selected)throw Error('Select a confirmed active character first');
  subject=selected.id;
 }
 const usedSlots=new Set(doc.refs.map(r=>Number(r.slot)).filter(n=>Number.isInteger(n)&&n>0));
 const slot=Array.from({length:9},(_,i)=>i+1).find(n=>!usedSlots.has(n));
 if(!slot)throw Error('No free Native row slot');
 const r={slot,tag:id,file,source:source(it),subject,retention:t==='identity'?'fully_preserved':['wardrobe','bodyshape'].includes(t)?'partially_copy':['prop','product','helper'].includes(t)?'prop':'reference',desc:String(it.desc||'')};
 if(t==='identity'&&str(it.voice))r.voice=str(it.voice);
 if(r.source==='refmod'){for(const k of ['strength','step_curve','members'])if(it[k]!=null)r[k]=clone(it[k])}
 doc.refs.push(r);
 return {raw:output(doc,legacy),tag:id,subject};
}
function cited(tagValue,shotRaw,otherText){
 const target=tag(tagValue);
 const has=text=>[...String(text||'').matchAll(/@([A-Za-z0-9_][A-Za-z0-9_-]*)/g)].some(m=>m[1]===target);
 if(has(otherText)||/<(?:Picture|Video|Audio|Subject)\s+\d+>/i.test(String(otherText||'')))return true;
 if(!str(shotRaw))return false;
 const p=typeof shotRaw==='string'?JSON.parse(shotRaw):shotRaw,shots=Array.isArray(p)?p:p?.shots;
 if(!Array.isArray(shots))throw Error('Review invalid Native Shot Plan first');
 for(const sh of shots){if(!sh||typeof sh!=='object')throw Error('Invalid Native shot');
  const refs=Array.isArray(sh.refs)?sh.refs:typeof sh.refs==='string'?sh.refs.split(/[\s,]+/):[];
  if(refs.some(x=>tag(x)===target)||has(JSON.stringify(sh))||/<(?:Picture|Video|Audio|Subject)\s+\d+>/i.test(JSON.stringify(sh)))return true;
 }
 return false;
}
export function buildDetach(raw,row,shotRaw='',otherText='',profileFor=()=>({})){
 const {doc,legacy}=readAssetPlan(raw);
 const found=doc.refs.filter(r=>r.file&&assetKey(r)===row.key);
 if(found.length!==1)throw Error('Select the exact active row in REFS');
 const r=found[0],id=tag(r.tag);
 if(cited(id,shotRaw,otherText))throw Error('Script cites @'+id+' or direct media/Subject ordinals. Review Script before removing references.');
 const remain=doc.refs.filter(x=>x!==r);
 if(r.subject!=null){
  const linked=remain.filter(x=>String(x.subject)===String(r.subject));
  if(r.retention==='fully_preserved'&&linked.length&&!compileReferenceFacts({refs:linked,subjects:doc.subjects},profileFor).subjects.some(s=>String(s.subject)===String(r.subject)))throw Error('Last identity plate has dependent refs. Remove or reassign them in REFS first.');
  if(!linked.length)delete doc.subjects[String(r.subject)];
 }
 doc.refs=remain;
 return {raw:output(doc,legacy),tag:id};
}
export function itemStamp(row){return JSON.stringify([row.key,row.type,row.name,row.tag,row.item,row.known,row.voice,row.ambiguous])}
