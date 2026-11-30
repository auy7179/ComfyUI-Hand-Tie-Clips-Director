/* Static, read-only Native draft preflight. No media loading or cache lookup. */
function parse(x){return typeof x==='string'?(x.trim()?JSON.parse(x):{}):x}
function tag(x){return String(x).trim().replace(/^@+/,'')}
export function normalizeShotRefs(value){
 if(value==null||value===false)return null;
 if(typeof value==='string'){const s=value.trim();if(!s)return null;if(s.toLowerCase()==='none')return [];value=s.split(/[\s,]+/)}
 if(!Array.isArray(value))throw Error('Invalid shot.refs');
 const tags=value.map(tag);if(tags.some(t=>!t))throw Error('Empty reference tag');return [...new Set(tags)];
}
export function preflightNativeDraft(shotPlan,refPlan,context={}){
 const errors=[],warnings=[],push=(list,hop,code,message)=>list.push({hop,code,message});
 let shots,refs;
 try{const s=parse(shotPlan),r=parse(refPlan);shots=Array.isArray(s)?s:s?.shots;refs=Array.isArray(r)?r:r?.refs??[];if(!Array.isArray(shots)||!shots.length||!Array.isArray(refs))throw Error('Invalid Native plan')}catch(e){push(errors,0,'PLAN_JSON',e.message);return {errors,warnings}}
 const registered=new Map();
 for(const r of refs){if(!r||typeof r!=='object'||!tag(r.tag??'')){push(errors,0,'REF_TAG','Invalid reference tag');continue}const t=tag(r.tag);if(registered.has(t))push(errors,0,'REF_DUPLICATE','Duplicate reference @'+t);registered.set(t,r)}
 const start=!!String(context.start_image_file||'').trim();
 const visual=[...registered.values()].filter(r=>String(r.file||'').trim());
 for(const [i,s] of shots.entries()){
  const h=i+1;if(!s||typeof s!=='object'||Array.isArray(s)){push(errors,h,'SHOT_OBJECT','Invalid shot object');continue}
  let selected;try{selected=normalizeShotRefs(s.refs)}catch(e){push(errors,h,'REFS_FIELD',e.message);continue}
  if(selected!==null)for(const t of selected)if(!registered.has(t))push(errors,h,'UNKNOWN_REF','Unknown reference @'+t);
  const anchor=String(s.anchor||'').trim().toLowerCase(),join=s.directives?.join;
  if(anchor==='restart'&&h===1)push(warnings,h,'FIRST_RESTART','Native normalizes restart on Hop 1; review opening');
  if(anchor==='restart'&&h>1){
   if(join==='continuous')push(errors,h,'RESTART_CONTINUOUS','Restart conflicts with continuous join');
   if(!start&&(selected?.length===0||selected===null&&!visual.length))push(errors,h,'RESTART_NO_MEDIA','Restart has no start image or selected references; select a dedicated plate or revise anchor');
   if(!start&&selected===null&&visual.length)push(warnings,h,'RESTART_FALLBACK','Native may auto-select scheduled or fallback refs at restart; review identity leakage');
   if(!start&&selected?.length&&!selected.some(t=>String(registered.get(t)?.file||'').trim()))push(warnings,h,'RESTART_NO_VISUAL','Selected refs have no configured visual file; Native media check required');
  }
  if(h>1&&join==='hard_cut'&&anchor!=='restart')push(warnings,h,'CUT_CARRY','Hard cut without restart can carry previous frame');
  if(context.talkModes?.[i]==='Silent'||context.talkModes?.[i]==='silent'){
   const candidates=selected===null?[...registered.values()]:selected.map(t=>registered.get(t)).filter(Boolean);
   if(context.globalVoice||candidates.some(r=>r.voice||r.source==='refmod'))push(warnings,h,'VOICE_UNVERIFIED','Silent intent is not proof of Native voice-off; verify row/inherited/global audio');
  }
 }
 if(Number(context.render_from)>1)push(warnings,0,'CACHE_UNVERIFIED','Partial render requires compatible preceding Hop cache; not checked here');
 if(context.last_frame_guide==='still'&&!start)push(errors,0,'LAST_FRAME_STILL','Last-frame still guide requires a start image');
 return {errors,warnings}
}
export function formatPreflight(item){return (item.hop?'Hop '+item.hop+': ':'')+item.message}
export function assertNativePreflight(report){if(report.errors.length)throw Error('Native preflight: '+report.errors.map(formatPreflight).join('; '));return report.warnings.map(formatPreflight)}
