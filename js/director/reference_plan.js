/* Preview-only review, never writes Native settings. */
const FIELDS=["hop","sceneId","joinIntent","subjectsPresent","subjectsAbsent","subjectsUnknown","visualTags","voiceIntent","faceReentry","reason"];
const exact=(o,keys)=>!!o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===keys.length&&keys.every(k=>Object.hasOwn(o,k));
export function validateRefPreview(plan,inventory,count){
 if(!exact(plan,["hops","missingAssets"])||!Array.isArray(plan.hops)||plan.hops.length!==count||!Number.isInteger(count)||count<1||count>24||!Array.isArray(plan.missingAssets)||plan.missingAssets.length>24)throw Error('Invalid Reference Plan');
 const configured=new Set(inventory.filter(r=>r.configured).map(r=>r.tag));
 const identities=new Set(inventory.filter(r=>r.type==='identity'&&r.subject!=null).map(r=>r.tag));
 const tags=(xs,allowed)=>{if(!Array.isArray(xs)||new Set(xs).size!==xs.length||xs.some(x=>typeof x!=='string'||!allowed.has(x)))throw Error('Unknown, unconfigured or duplicate REFS tag');return xs};
 const validText=(v,n)=>typeof v==='string'&&v.trim()&&v.length<=n;
 for(const [i,r] of plan.hops.entries()){
  if(!exact(r,FIELDS)||r.hop!==i+1||!validText(r.sceneId,80)||!validText(r.reason,500)||!(i===0?['start']:['continuous','cut','unknown']).includes(r.joinIntent)||!['silent','speaking','unknown'].includes(r.voiceIntent)||typeof r.faceReentry!=='boolean')throw Error('Invalid Reference Plan Hop '+(i+1));
  const p=tags(r.subjectsPresent,identities),a=tags(r.subjectsAbsent,identities),u=tags(r.subjectsUnknown,identities),all=[...p,...a,...u];
  if(all.length!==identities.size||new Set(all).size!==identities.size)throw Error('Incomplete/overlapping subject presence');
  const bySubject=new Map();
   for(const [state,list] of [["present",p],["absent",a],["unknown",u]])for(const tag of list){const subject=String(inventory.find(x=>x.tag===tag).subject);if(bySubject.has(subject)&&bySubject.get(subject)!==state)throw Error("Conflicting presence for Subject "+subject);bySubject.set(subject,state)}
   const visual=tags(r.visualTags,configured);
  if(visual.length>9||visual.some(x=>a.includes(x)))throw Error('Invalid visual selection');
 }
 if(plan.missingAssets.some(x=>!validText(x,250)||x.includes('@')))throw Error('Invalid missing asset request');
 return JSON.parse(JSON.stringify(plan));
}
export function referenceReviewWarnings(plan,inventory,globalVoice=false){
 const result=[];
 for(const h of plan.hops){
  const selected=inventory.filter(r=>h.visualTags.includes(r.tag));
  if(h.subjectsUnknown.length||selected.some(r=>r.type==='auto'))result.push('Hop '+h.hop+': uncertain subject presence or role / ตรวจตัวละครหรือประเภท Ref');
  const subjectsOf=tags=>new Set(inventory.filter(r=>tags.includes(r.tag)&&r.subject!=null).map(r=>String(r.subject)));
   const present=subjectsOf(h.subjectsPresent),absent=subjectsOf(h.subjectsAbsent),selectedIdentity=subjectsOf(selected.filter(r=>r.type==='identity').map(r=>r.tag));
   if([...present].some(id=>!selectedIdentity.has(id)))result.push('Hop '+h.hop+': visible identity without selected plate; may be intentional pin carry / ตรวจความต่อเนื่อง');
   if(selected.some(r=>['wardrobe','bodyshape','pose_motion'].includes(r.type)&&r.subject!=null&&absent.has(String(r.subject))))result.push('Hop '+h.hop+': asset of absent Subject selected; verify intentional isolated detail / ตรวจช็อตเฉพาะสินค้า');
  if(h.voiceIntent==='silent'&&(globalVoice||selected.some(r=>r.voice)))result.push('Hop '+h.hop+': voice coupling risk; Native voice-off not verified / ยังไม่ได้ปิดเสียง Native');
  if(selected.some(r=>r.source==='refmod'))result.push('Hop '+h.hop+': RefMod expanded picture count and media availability require Native check');
  if(h.joinIntent==='cut')result.push('Hop '+h.hop+': cut intent only; Native restart not applied');
 }
 if(inventory.some(r=>r.locked))result.push('Locked references exist; no locks or schedules have been changed.');
 return result;
}
