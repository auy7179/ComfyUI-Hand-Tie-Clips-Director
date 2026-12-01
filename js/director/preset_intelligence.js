/* Category-aware recommendation foundation. No synthetic native IDs.
   Applied state is separate from the chat proposal. */
export const CORE=["camera","light","lens","style","ambience","music"];
const OPTIONAL=["colour","fx","place","wardrobe","pose","combat","character","tv_show","era","accent","talkstyle"];
const hints=[
 [/สยอง|ผี|หลอน|horror|dread|scary|thriller/i,"dread eerie shadow dark suspense uncanny slow tension noir"],
 [/น้ำหอม|หรู|luxury|perfume|commercial|โฆษณา/i,"luxury commercial product portrait elegant cinematic rim soft"],
 [/โรแมนติก|romance|รัก|อบอุ่น/i,"warm soft intimate gentle natural romantic"],
 [/กระจก|mirror|reflection/i,"mirror reflection"],
 [/แสงฟ้า|blue light|cool blue/i,"blue cyan cool indigo"],
 [/แสงส้ม|amber|orange light/i,"amber warm golden"],
 [/เดิน|walk|tracking/i,"walk tracking dolly"],
 [/ต่อสู้|fight|combat|แอ็กชัน/i,"combat action dynamic"],
 [/เต้น|dance/i,"dance rhythm"],
 [/ฝน|rain/i,"rain storm thunder"]
];
const norm=x=>String(x||"").toLowerCase();
export const MANUAL_ONLY=["character","wardrobe","place","era","accent","talkstyle","tv_show","fix:steering","fix:link_prev_hop","fix:fx_timing","fix:pov","fix:talk_mode"];
export const AUTO_BASE=["camera","light","lens","style","ambience","music","colour","fix:motion","fix:energy","fix:expression","fix:life","fix:expr_read","fix:sound_mode"];
export function recommendationPolicy(query,refs=[]){
 const q=String(query||""),categories=[...AUTO_BASE];
 if(/ต่อสู้|ต่อย|เตะ|fight|combat|martial arts/i.test(q))categories.push("combat");
 if(/ท่าเต้น|เต้น|ท่าโพส|โพสท่า|dance|pose|choreography/i.test(q))categories.push("pose");
 if(/เอฟเฟกต์|เอฟเฟค|visual effect|special effect|\bVFX\b|lens flare|หมอก|fog|smoke|ควัน/i.test(q))categories.push("fx");
 const inventory=refs.map(r=>({tag:String(r.tag||""),subject:r.subject??null,type:String(r.type||"auto"),name:String(r.name||""),gender:String(r.gender||""),language:String(r.language||""),accent:String(r.accent||""),voice:!!r.voice,locked:!!r.locked,profileKnown:!!r.profileKnown,retention:String(r.retention||"")}));
 return {categories,inventory,manualOnly:[...MANUAL_ONLY],basis:"reference metadata only; no image analysis"};
}
export function manualOnly(category){return MANUAL_ONLY.includes(category)}
export function compactReason(row){return row.reasonStale?"User override / เหตุผลเดิมอาจไม่ตรงกับค่าปัจจุบัน":row.reason||"Review direction / ตรวจการกำกับ";}

export function shortlist(catalog,query,{hops=1,cast=0,policy=recommendationPolicy(query)}={}){
 const q=norm(query),tokens=[...new Set((q+" "+hints.filter(([re])=>re.test(q)).map(x=>x[1]).join(" ")).match(/[a-z][a-z0-9-]{2,}|[\u0e00-\u0e7f]{3,}/g)||[])].filter(x=>!["the","and","for","with","hop","recommend","presets","current","conversation","scope","vertical"].includes(x));
 const pool=catalog.filter(p=>!p.metadataOnly&&policy.categories.includes(p.category)&&!(hops===1&&(p.multi_hop_only||p.multi_hop))&&!(cast===1&&p.category==="camera"&&/vertical.stack|two.shot|duet|ensemble/i.test(p.id+" "+p.label))&&!/nsfw|erotic|fetish|bdsm|strip.tease|voyeuristic|intimate.skin.foley/i.test([p.id,p.label,p.group].join(" ")));
 const ranked=pool.map(p=>{const name=norm([p.id,p.label,p.group,p.thai].join(" ")),rule=norm(p.rule);return {p,score:tokens.reduce((n,t)=>n+(name.includes(t)?5:rule.includes(t)?1:0),0)}});
 // Core pools always shown, zero score not evidence of relevance. AI may abstain.
 return [...CORE,...OPTIONAL].flatMap(cat=>ranked.filter(x=>x.p.category===cat&&(CORE.includes(cat)||x.score>=5)).sort((a,b)=>b.score-a.score).slice(0,CORE.includes(cat)?5:2).map(x=>x.p));
}
// Keep the common look candidates, then add beat-local options in round-robin
// order. The backend accepts at most 100 candidates. No invented IDs.
export function beatShortlist(catalog,query,beats,options={}){
 const base=shortlist(catalog,query,options),out=new Map(base.map(p=>[p.key,p]));
 if(!Array.isArray(beats)||!beats.length)return [...out.values()].slice(0,100);
 const local=beats.slice(0,24).map(b=>shortlist(catalog,[b.location,b.start,b.action,b.acting,b.end,b.sound].filter(Boolean).join(" "),options).filter(p=>["camera","lens","light","ambience","pose","combat","fx"].includes(p.category)));
 for(let i=0;i<12&&out.size<100;i++)for(const list of local){const p=list[i];if(p&&!out.has(p.key)&&out.size<100)out.set(p.key,p)}
 return [...out.values()].slice(0,100);
}
export function catalogEntry(catalog,key,category,id){
 const matches=catalog.filter(p=>!p.metadataOnly&&p.key===key&&p.category===category&&String(p.id)===String(id));
 if(matches.length!==1)throw Error("Missing/ambiguous catalog identity: "+category+" / "+id);
 return matches[0];
}
export function parseDirections(answer,pool,hops,scope,all=false,fixes={}){
 const result=[],seen=new Set();
 for(const m of String(answer||"").matchAll(/\[\[DIR:([^\]\r\n]+)\]\]/g)){
  const [target,cat,kind,value,...reason]=m[1].split("|");
  if(!(target==="global"||/^\d+$/.test(target)&&Number(target)>=1&&Number(target)<=hops)||(!all&&target!==scope)||![...CORE,...OPTIONAL].includes(cat)||!["preset","auto","custom","inherit"].includes(kind)||target==="global"&&kind==="inherit")continue;
  const k=target+"|"+cat;if(seen.has(k))continue;
  const p=kind==="preset"?pool.find(x=>x.key===value&&x.category===cat):null;
  if(kind==="preset"&&!p||kind==="custom"&&(!value?.trim()||value.length>800))continue;
  seen.add(k);result.push({scope:target,category:cat,kind,key:p?.key||"",id:p?.id||"",text:kind==="custom"?value:"",reason:reason.join("|").slice(0,350),enabled:true,locked:false});
 }
 for(const m of String(answer||"").matchAll(/\[\[PERF:([^\]\r\n]+)\]\]/g)){
 const [target,fix,value,...reason]=m[1].split("|");
 if(!(target==="global"||/^\d+$/.test(target)&&+target>=1&&+target<=hops)||(!all&&target!==scope)||!Object.hasOwn(fixes,fix))continue;
 const val=fixes[fix].find(x=>x.toLowerCase()===String(value).toLowerCase()),cat="fix:"+fix,k=target+"|"+cat;
 if(!val||seen.has(k))continue;seen.add(k);result.push({scope:target,category:cat,kind:"fix",value:val,reason:reason.join("|").slice(0,350),enabled:true,locked:false});
 }
 return result.slice(0,144);
}
export function effectivePresets(state,scope){
 const global=state.presets?.global||[],local=state.presets?.[scope]||[],pol=state.directionPolicy?.[scope]||{};
 if(scope==="global")return global.filter(p=>!["auto","custom"].includes(pol[p.category]?.kind));
 return [...global.filter(p=>!["override","auto","custom"].includes(pol[p.category]?.kind)&&!["auto","custom"].includes(state.directionPolicy?.global?.[p.category]?.kind)),...local.filter(p=>!["auto","custom","inherit"].includes(pol[p.category]?.kind))];
}
export function customRules(state,scope){
 const global=state.directionPolicy?.global||{},local=scope==="global"?{}:state.directionPolicy?.[scope]||{};
 return Object.entries({...global,...Object.fromEntries(Object.entries(local).filter(([,v])=>v.kind!=="inherit"))}).filter(([,v])=>v.kind==="custom").map(([cat,v])=>cat.toUpperCase()+" CUSTOM DIRECTION: "+v.text);
}
export function applyDirectionRows(state,items,catalog,record,fixes={}){
 const next=JSON.parse(JSON.stringify({presets:state.presets||{},directionPolicy:state.directionPolicy||{},dialModes:state.dialModes||{},fixes:state.fixes||{}}));
 for(const x of items.filter(x=>x.enabled)){
  const k=x.scope,c=x.category;
  if(!(k==="global"||/^\d+$/.test(k)&&+k>=1&&+k<=Number(state.hops))||!([...CORE,...OPTIONAL].includes(c)||c.startsWith('fix:')&&Object.hasOwn(fixes,c.slice(4))))throw Error("Invalid scope/category");
  if(next.directionPolicy[k]?.[c]?.locked&&!x.userEdited)throw Error("Locked category: "+k+" / "+c);
  if(k!=="global"&&next.directionPolicy.global?.[c]?.locked&&!x.userEdited)throw Error("Global category locked: "+c);
  if(c.startsWith("fix:")){
 const fix=c.slice(4);if(x.kind==="inherit"&&k!=="global"){if(next.fixes[k])delete next.fixes[k][fix]}else{if(x.kind!=="fix"||!fixes[fix].includes(x.value))throw Error("Invalid FIX value");(next.fixes[k]??={})[fix]=x.value}
 (next.directionPolicy[k]??={})[c]={kind:x.kind,locked:!!x.locked,source:x.userEdited?"user":"ai"};continue;
 }
 if(!["preset","auto","custom","inherit"].includes(x.kind)||k==="global"&&x.kind==="inherit")throw Error("Invalid mode");
  const stack=x.kind==="preset"?(Array.isArray(x.items)?x.items:[{key:x.key,id:x.id}]):[];
  const ps=stack.map(i=>catalogEntry(catalog,i.key,c,i.id));if(x.kind==="preset"&&!ps.length)throw Error("Empty preset stack");
  if(ps.some(p=>Number(state.hops)===1&&(p.multi_hop||p.multi_hop_only)))throw Error("Multi-hop preset requires multiple hops");
  if(new Set(ps.map(p=>p.key)).size!==ps.length||ps.length>6)throw Error("Invalid stack");
  if(x.kind==="preset"&&x.mode==="split"&&(!["wardrobe","character","combat"].includes(c)||x.inheritance==="add"||stack.some(i=>!i.subject)||new Set(stack.map(i=>i.subject)).size!==stack.length))throw Error("Invalid split assignment");
  if(x.kind==="custom"&&(!String(x.text||"").trim()||x.text.length>800))throw Error("Custom direction required (max 800 chars)");
  if(x.kind==="preset"&&k!=="global"&&x.inheritance==="add"&&(next.dialModes.global?.[c]==="split"||next.directionPolicy.global?.[c]?.kind==="custom"))throw Error("Use Override for global split/custom directions");
  next.presets[k]=(next.presets[k]||[]).filter(p=>p.category!==c);
  for(let i=0;i<ps.length;i++)next.presets[k].push({...record(ps[i],x.locked?"Enforce":"Suggest"),directorSubject:x.mode==="split"?stack[i].subject||"":""});
  (next.directionPolicy[k]??={})[c]={kind:x.kind==="preset"?(k!=="global"&&x.inheritance==="add"?"add":"override"):x.kind,text:x.kind==="custom"?x.text:"",locked:!!x.locked,source:x.userEdited?"user":"ai"};
  if(ps.length)(next.dialModes[k]??={})[c]=["sequence","blend","split"].includes(x.mode)?x.mode:"sequence";else if(next.dialModes[k])delete next.dialModes[k][c];
 }
 return next;
}
export function recommendationPrompt(pool,scope,hops,all,fixes={}){
 return "DIRECTOR RECOMMENDATIONS: consider CAMERA, LIGHT, LENS, STYLE, AMBIENCE, MUSIC independently. Do not force a preset. For each relevant category emit [[DIR:scope|category|preset|EXACT_KEY|short reason]], [[DIR:scope|category|auto||reason]], or [[DIR:scope|category|custom|English direction|reason]]. For a hop use inherit when global already suits. Never invent keys; only use the listed category. No pipes/brackets/newlines in field text. Auto means no forced preset. "+(all?"Plan GLOBAL shared look plus differing camera/acting/sound per Hop 1–"+hops+". Use numeric scope for individual hops.":"Only scope "+scope+".")+" For performance emit [[PERF:scope|fix|value|reason]] using valid values "+JSON.stringify(fixes)+". For multi-hop, vary motion, energy, expression and sound where appropriate; preserve physical continuity. Use the user's chat language. Do not modify locked fields. Candidates grouped by category:\n"+pool.map(p=>p.category+" | "+p.key+" | "+p.id+" | "+p.label+" | "+String(p.rule||"").slice(0,420)).join("\n");
}

export function parseStructuredDirections(rows,pool,hops,scope,all,fixes,subjects=[]){
 if(!Array.isArray(rows)||!rows.length)throw Error("No validated recommendation returned");
 const seen=new Set();
 return rows.map(x=>{
  if(!x||!(x.scope==="global"||/^[0-9]+$/.test(x.scope)&&+x.scope>=1&&+x.scope<=hops)||(!all&&x.scope!==scope)||seen.has(x.scope+"|"+x.category))throw Error("Invalid recommendation scope");
  seen.add(x.scope+"|"+x.category);
  if(typeof x.reason!=="string"||!x.reason.trim())throw Error("Missing recommendation reason");
  const row={scope:x.scope,category:x.category,kind:x.kind,mode:x.mode,reason:x.reason,enabled:true,locked:false,text:x.text||"",value:x.value||""};
  if(x.category.startsWith("fix:")){if(x.kind!=="fix"||!fixes[x.category.slice(4)]?.includes(x.value))throw Error("Invalid performance recommendation");return row}
  if(![...CORE,...OPTIONAL].includes(x.category))throw Error("Invalid recommendation category");
  if(x.kind==="preset"){
   if(!Array.isArray(x.keys)||!x.keys.length||x.keys.length>6||new Set(x.keys).size!==x.keys.length||!["sequence","blend","split"].includes(x.mode))throw Error("Invalid preset stack");
   const tags=x.subjects||[];
   if(x.mode==="split"&&(!["wardrobe","character","combat"].includes(x.category)||tags.length!==x.keys.length||new Set(tags).size!==tags.length||tags.some(t=>!subjects.includes(t))))throw Error("Invalid subject split");
   row.items=x.keys.map((key,i)=>{const matches=pool.filter(p=>p.key===key&&p.category===x.category&&!p.metadataOnly);if(matches.length!==1)throw Error("Invalid candidate key");return {key,id:matches[0].id,subject:tags[i]||""}});
   row.key=row.items[0].key;row.id=row.items[0].id;
  }else if(!["auto","custom","inherit"].includes(x.kind)||x.scope==="global"&&x.kind==="inherit"||x.kind==="custom"&&(!row.text.trim()||row.text.length>800))throw Error("Invalid fallback");
  return row;
 });
}

export function unresolvedDirectionPairs(failed=[],rows=[]){
 const existing=new Set((rows||[]).map(r=>r.scope+"|"+r.category));
 const seen=new Set();
 return (failed||[]).filter(p=>{
  if(!Array.isArray(p)||p.length!==2||p.some(x=>typeof x!=="string"))return false;
  const k=p.join("|");if(existing.has(k)||seen.has(k))return false;seen.add(k);return true;
 });
}
export function mergeDirectionRetry(card,rows,requested,response){
 const allowed=new Set(requested.map(p=>p.join("|")));
 const prior=card.directions||[], existing=new Set(prior.map(r=>r.scope+"|"+r.category));
 const add=[];
 for(const r of rows){
  const k=r.scope+"|"+r.category;
  if(!allowed.has(k)||existing.has(k))throw Error("Retry returned unrelated or existing setting; original card preserved");
  existing.add(k);add.push(r);
 }
 const directions=[...prior,...add];
 const directionFailed=unresolvedDirectionPairs([...(card.directionFailed||[]),...(response.director_failed_pairs||[])],directions);
 const directionUnmapped=Math.max(0,Number(card.directionUnmapped)||0)+Math.max(0,Number(response.director_unmapped)||0);
 const directionWarnings=directionFailed.map(p=>p.join(" · ")+": no validated tool selection");
 if(directionUnmapped)directionWarnings.push(directionUnmapped+" unmapped response row/error(s); use a fresh recommendation for these.");
 return {directions,directionFailed,directionUnmapped,directionWarnings,directionPartial:!!(directionFailed.length||directionUnmapped)};
}

// Values mirror the Native STANDARD defaults in sandtie_ui.js.
// This classifies values, not their provenance (user vs legacy AI).
export function protectedControlStatus(state){
 const nativeDefaults={talk_mode:"Auto",pov:"Off",steering:"Blocks 0–24 (Voice Safe)",link_prev_hop:"Off",fx_timing:"Delayed mid"};
 const defaults=[],changed=[];
 for(const [scope,rows] of Object.entries(state.presets||{}))for(const p of rows||[])if(manualOnly(p.category))changed.push(scope+" · "+p.category);
 for(const [scope,fixes] of Object.entries(state.fixes||{}))for(const [k,v] of Object.entries(fixes||{})){
  if(!manualOnly("fix:"+k))continue;
  const label=scope+" · "+k+" = "+v;
  (nativeDefaults[k]===v?defaults:changed).push(label);
 }
 return {defaults:[...new Set(defaults)],changed:[...new Set(changed)]};
}
