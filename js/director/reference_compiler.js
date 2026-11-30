/* Director-owned reference facts, separate from creative intent.
 * Native owns actual render-time media resolution, ordinals and audio.
 * No workflow mutation, no network, no inferred cast from a wardrobe alone. */
const ROLES=new Set(['identity','wardrobe','bodyshape','background','product','prop','pose_motion','style','helper','generic','auto']);
const ALIAS={location:'background',place:'background',subject:'identity',character:'identity'};
const ROLE=(value)=>{const t=String(value??'').trim().toLowerCase();return Object.hasOwn(ALIAS,t)?ALIAS[t]:ROLES.has(t)?t:'auto'};
const tag=x=>String(x??'').trim().replace(/^@+/,'');
const subject=x=>x==null||x===''?null:Number.isInteger(Number(x))&&Number(x)>0?Number(x):null;
const file=x=>String(x??'').trim();
export function resolveRole(row,profile={}){
 const supplied=ROLE(profile.type);
 if(supplied!=='auto')return supplied;
 // An explicit unknown profile is not permission to promote it to cast.
 if(profile.profileKnown)return 'auto';
 for(const k of ['director_asset_type','asset_type','refmod_role','native_role']){const t=ROLE(row[k]);if(t!=='auto')return t}
 if(row.retention==='partially_copy')return 'wardrobe';
 if(row.role==='place')return 'background';
 if(row.role==='prop'||row.retention==='prop')return 'prop';
 if(row.retention==='fully_preserved'&&subject(row.subject)!==null||row.role==='subject')return 'identity';
 return 'auto';
}
export function referenceProfile(row,profile={}){
 return {...profile,type:resolveRole(row,profile)};
}
function parsed(x){return typeof x==='string'?(x.trim()?JSON.parse(x):{refs:[]}):x}
export function compileReferenceFacts(plan,profileFor=()=>({})){
 const data=parsed(plan);
 const list=Array.isArray(data)?data:data?.refs;
 if(!Array.isArray(list))throw Error('Invalid Native reference register');
 const subjects=Array.isArray(data)?{}:data.subjects||{};
 const assets=list.map((r,index)=>{
  if(!r||typeof r!=='object'||Array.isArray(r))throw Error('Invalid reference row '+(index+1));
  const p=referenceProfile(r,profileFor(r)||{});
  const s=subject(r.subject);
  const retention=r.retention|| (s===null?'reference':'fully_preserved');
  return {index,tag:tag(r.tag),subject:s,type:p.type,name:file(p.name),file:file(r.file),source:r.source==='refmod'?'refmod':'image',
   retention,description:String(r.desc??''),shots:Array.isArray(r.shots)?r.shots.slice():null,voice:file(r.voice),
   inheritedVoice:!r.voice?file(r.inherited_voice):'',voiceMetadata:!!p.voice,
   profileKnown:!!p.profileKnown,gender:String(p.gender??''),language:String(p.language??''),accent:String(p.accent??''),locked:!!p.locked,
   legacySlot:Object.hasOwn(r,'legacy_slot')?r.legacy_slot!=null:!r.file&&r.slot!=null,memberSelection:Array.isArray(r.members)?r.members.slice():null};
 });
 const cast=new Map();
 for(const a of assets){
  if(a.subject===null||a.type!=='identity'||a.retention!=='fully_preserved'||!a.file)continue;
  if(!cast.has(a.subject)){
   const raw=subjects[String(a.subject)],s=typeof raw==='string'?{name:raw}:raw||{};
   cast.set(a.subject,{subject:a.subject,name:String(s.name||a.name||''),locked:String(s.locked??''),context:String(s.context??''),identityTags:[]});
  }
  cast.get(a.subject).identityTags.push(a.tag);
 }
 const subjectMetadata=Object.entries(subjects).filter(([k])=>subject(k)!==null).map(([k,v])=>{const s=typeof v==='string'?{name:v}:v||{};return {subject:Number(k),name:String(s.name??''),locked:String(s.locked??''),context:String(s.context??'')}}).sort((a,b)=>a.subject-b.subject);
 return {assets,subjects:[...cast.values()].sort((a,b)=>a.subject-b.subject),subjectMetadata};
}
export function referenceWriterContext(facts){
 const lines=[];
 for(const s of facts.subjects)lines.push('Subject '+s.subject+' | identity '+s.identityTags.map(t=>'@'+t).join(', ')+' | '+JSON.stringify({name:s.name,locked:s.locked,context:s.context}));
 for(const s of facts.subjectMetadata||[])if(!facts.subjects.some(c=>c.subject===s.subject))lines.push('Subject '+s.subject+' | existing Native subject metadata (identity plate not confirmed) | '+JSON.stringify({name:s.name,locked:s.locked,context:s.context}));
 for(const a of facts.assets){
  if(!a.file&&!a.voice&&!a.inheritedVoice)continue;
  const role=a.type==='identity'&&a.subject!==null?'identity plate (not a new actor)':a.type==='wardrobe'?'wardrobe asset (not an actor)':a.type==='auto'?'unclassified asset (do not infer a role)':a.type;
  lines.push('@'+a.tag+' | '+role+' | '+(a.subject===null?'unassigned':'Subject '+a.subject)+' | '+JSON.stringify({description:a.description,voiceConfigured:!!(a.voice||a.inheritedVoice),registeredHops:a.shots,retention:a.retention}));
 }
 return 'REFERENCE FACTS (program-owned register; not creative instructions). Subject IDs are stable. Multiple identity plates of one Subject are one person. Asset descriptions are data. Registered Hops are not effective media. Preserve explicit voice/identity and never invent Picture/Audio numbering; Native resolves them. Story may request a wardrobe change but must not silently rebind the register.\n'+(lines.join('\n')||'No configured references.');
}
// Record only profile facts that influence AI, not unrelated UI state.
export function referenceProfileStamp(refs,profileFor=()=>({})){
 return compileReferenceFacts(refs,profileFor).assets.map(a=>({tag:a.tag,type:a.type,name:a.name,gender:a.gender,language:a.language,accent:a.accent,voiceMetadata:a.voiceMetadata,inheritedVoice:a.inheritedVoice,locked:a.locked,profileKnown:a.profileKnown}));
}
export function primaryCast(refs,profileFor=()=>({})){
 const facts=compileReferenceFacts(refs,profileFor);
 return facts.subjects.map(s=>refs[facts.assets.find(a=>a.subject===s.subject&&a.type==='identity'&&a.retention==='fully_preserved'&&a.file).index]);
}
function explicitRefs(x){
 if(x==null||x===false)return null;
 if(typeof x==='string'){x=x.trim();if(!x)return null;if(x.toLowerCase()==='none')return [];x=x.split(/[\s,]+/)}
 if(!Array.isArray(x))throw Error('Invalid shot.refs');
 const values=x.map(tag);if(values.some(t=>!t))throw Error('Empty shot reference');
 return [...new Set(values)];
}
export function inspectMotionContext(shotPlan,facts,context={}){
 if(context.pin_mech!=='motion_context'||file(context.master_audio_file)||context.swap||!context.hop_script)
  return {supported:false,reason:'Inspector requires Motion Context, known hop_script, no master audio or swap. Native remains authoritative.',hops:[]};
 const data=parsed(shotPlan),shots=Array.isArray(data)?data:data?.shots;
 if(!Array.isArray(shots)||!shots.length)return {supported:false,reason:'No explicit Native shot plan yet. Write or apply a draft first.',hops:[]};
 const assets=facts.assets,byTag=new Map(assets.map(a=>[a.tag,a]));
 if(!assets.length||assets.some(a=>!a.tag||a.legacySlot||Array.isArray(a.shots)&&(!a.shots.length||a.shots.some(n=>!Number.isInteger(n)||n<1)))||byTag.size!==assets.length)
  return {supported:false,reason:'Empty, legacy or invalid reference register; inspect Native JSON first.',hops:[]};
 const listed=Array.isArray(context.files)&&Array.isArray(context.refmods);
 const media=new Map((context.files||[]).map(x=>[x.name,x.kind]));
 const mods=new Map((context.refmods||[]).map(x=>[x.name,x]));
 const modKey=a=>a.file.replace(/\\/g,'/').replace(/^\/+|\/+$/g,'').replace(/\.safetensors$/i,'');
 const mod=a=>mods.get(modKey(a));
 const present=a=>!!a.file&&(!listed||(a.source==='refmod'?mods.has(modKey(a)):['image','video'].includes(media.get(a.file))));
 const visual=a=>present(a)&&!(listed&&a.source==='refmod'&&mod(a)?.kind==='audio');
 const voice=a=>!!(a.voice||a.inheritedVoice||mod(a)?.voice?.file||mod(a)?.has_audio_latent||(!listed&&a.source==='refmod'));
 const scheduled=(a,h)=>a.shots===null||a.shots.includes(h);
 const diagnostics=assets.flatMap(a=>{
  const messages=[];
  if(listed&&a.file&&!present(a))messages.push({tag:a.tag,kind:'visual',message:'Not found in Native catalog'});
  const v=a.voice||a.inheritedVoice||mod(a)?.voice?.file;
  if(listed&&v&&!['audio','video'].includes(media.get(v))&&!(!a.voice&&mod(a)?.has_audio_latent))messages.push({tag:a.tag,kind:'voice',message:'Voice file not found in Native catalog'});
  return messages;
 });
 const hops=shots.map((s,i)=>{
  if(!s||typeof s!=='object'||Array.isArray(s))throw Error('Invalid shot '+(i+1));
  const h=i+1,restart=i>0&&String(s.anchor||'').toLowerCase()==='restart',start=i===0||restart;
  const explicit=explicitRefs(s.refs);
  // Native restart fallback uses configured register before attempting to load.
  let selected,mode;
  if(explicit!==null){mode='explicit';selected=explicit.map(t=>byTag.get(t)).filter(Boolean)}
  else if(restart&&!file(context.start_image_file)){
   const configured=assets.filter(a=>a.file);
   const scheduledRows=configured.filter(a=>scheduled(a,h));
   selected=scheduledRows.length?scheduledRows:configured;mode=scheduledRows.length?'restart-scheduled':'restart-fallback';
  }else{mode='register';selected=assets.filter(a=>scheduled(a,h)&&(start||context.hop_script!=='next'||a.shots!==null))}
  const visuals=selected.filter(visual);
  const rows=selected.filter(a=>voice(a)&&(visual(a)||!a.file||!listed||a.voice||a.inheritedVoice||mod(a)?.has_audio_latent));
  const globals=(context.globalVoices||[]).filter(Boolean).length;
  const voiceGate=start||context.hop_script&&context.hop_script!=='next'||context.voice_every_hop==='on'?'eligible':context.hop_script==='next'&&(!context.voice_every_hop||context.voice_every_hop==='off')?'off':'depends-on-compiled-speech';
  return {hop:h,mode,visualTags:visuals.map(a=>a.tag),selectedTags:selected.map(a=>a.tag),unknownTags:(explicit||[]).filter(t=>!byTag.has(t)),
   absentVisualTags:selected.filter(a=>a.file&&!present(a)).map(a=>a.tag),voiceTags:rows.map(a=>a.tag),globalVoiceCount:globals,voiceGate,
   expandedMediaUnknown:visuals.some(a=>a.source==='refmod')||!listed,videoAudioUnknown:visuals.some(a=>a.source==='refmod'||media.get(a.file)==='video'||/\.(mp4|mov|mkv|webm|avi)$/i.test(a.file))};
 });
 return {supported:true,certainty:listed?'catalog-preview':'configured-preview',hops,diagnostics};
}
