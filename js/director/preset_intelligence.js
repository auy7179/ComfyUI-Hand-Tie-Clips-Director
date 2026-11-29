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
export function shortlist(catalog,query,{hops=1,cast=0}={}){
 const q=norm(query),tokens=[...new Set((q+" "+hints.filter(([re])=>re.test(q)).map(x=>x[1]).join(" ")).match(/[a-z][a-z0-9-]{2,}|[\u0e00-\u0e7f]{3,}/g)||[])].filter(x=>!["the","and","for","with","hop","recommend","presets","current","conversation","scope","vertical"].includes(x));
 const pool=catalog.filter(p=>!p.metadataOnly&&[...CORE,...OPTIONAL].includes(p.category)&&!(hops===1&&(p.multi_hop_only||p.multi_hop))&&!(cast===1&&p.category==="camera"&&/vertical.stack|two.shot|duet|ensemble/i.test(p.id+" "+p.label))&&!/nsfw|erotic|fetish|bdsm|strip.tease|voyeuristic|intimate.skin.foley/i.test([p.id,p.label,p.group].join(" ")));
 const ranked=pool.map(p=>{const name=norm([p.id,p.label,p.group,p.thai].join(" ")),rule=norm(p.rule);return {p,score:tokens.reduce((n,t)=>n+(name.includes(t)?5:rule.includes(t)?1:0),0)}});
 // Core pools always shown, zero score not evidence of relevance. AI may abstain.
 return [...CORE,...OPTIONAL].flatMap(cat=>ranked.filter(x=>x.p.category===cat&&(CORE.includes(cat)||x.score>=5)).sort((a,b)=>b.score-a.score).slice(0,CORE.includes(cat)?5:2).map(x=>x.p));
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
  const p=x.kind==="preset"?catalogEntry(catalog,x.key,c,x.id):null;
  if(p&&(Number(state.hops)===1&&(p.multi_hop||p.multi_hop_only)))throw Error("Multi-hop preset requires multiple hops");
  if(x.kind==="custom"&&(!String(x.text||"").trim()||x.text.length>800))throw Error("Custom direction required (max 800 chars)");
  next.presets[k]=(next.presets[k]||[]).filter(p=>p.category!==c);
  if(p)next.presets[k].push(record(p,x.locked?"Enforce":"Suggest"));
  (next.directionPolicy[k]??={})[c]={kind:x.kind==="preset"?"override":x.kind,text:x.kind==="custom"?x.text:"",locked:!!x.locked,source:x.userEdited?"user":"ai"};
  if(next.dialModes[k])delete next.dialModes[k][c];
 }
 return next;
}
export function recommendationPrompt(pool,scope,hops,all,fixes={}){
 return "DIRECTOR RECOMMENDATIONS: consider CAMERA, LIGHT, LENS, STYLE, AMBIENCE, MUSIC independently. Do not force a preset. For each relevant category emit [[DIR:scope|category|preset|EXACT_KEY|short reason]], [[DIR:scope|category|auto||reason]], or [[DIR:scope|category|custom|English direction|reason]]. For a hop use inherit when global already suits. Never invent keys; only use the listed category. No pipes/brackets/newlines in field text. Auto means no forced preset. "+(all?"Plan GLOBAL shared look plus differing camera/acting/sound per Hop 1–"+hops+". Use numeric scope for individual hops.":"Only scope "+scope+".")+" For performance emit [[PERF:scope|fix|value|reason]] using valid values "+JSON.stringify(fixes)+". For multi-hop, vary motion, energy, expression and sound where appropriate; preserve physical continuity. Use the user's chat language. Do not modify locked fields. Candidates grouped by category:\n"+pool.map(p=>p.category+" | "+p.key+" | "+p.id+" | "+p.label+" | "+String(p.rule||"").slice(0,420)).join("\n");
}
