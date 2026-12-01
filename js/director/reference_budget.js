/* Read-only header estimate of Native register check_kind_caps.
 * Counts selected visual image members, not Qwen looks or tokens.
 * Native register cap uses row.shots even when shot.refs overrides a hop. */
export function estimateRegisterBudget(refPlan,count,headers){
 const parsed=typeof refPlan==='string'?JSON.parse(refPlan||'{}'):refPlan;
 const rows=Array.isArray(parsed)?parsed:parsed?.refs??[];
 if(!Array.isArray(rows)||!Number.isInteger(count)||count<1||count>24)throw Error('Invalid register or Hop count');
 const assets=[];
 for(const r of rows){
  if(!r||typeof r!=='object')throw Error('Invalid reference row');
  if(!r.file&&!r.slot)continue;
  const tag=String(r.tag||'?'),source=String(r.source||'image').toLowerCase(),shots=r.shots==null?null:r.shots;
  if(shots!==null&&(!Array.isArray(shots)||!shots.length||shots.some(x=>!Number.isInteger(Number(x))||Number(x)<1)))throw Error('@'+tag+': invalid register schedule');
  let pictures=null;
  if(source==='image'&&r.file&&/\.(?:png|jpe?g|webp|bmp|tiff?|gif)$/i.test(r.file))pictures=1;
  if(source==='refmod'&&r.file){
   const header=headers.get(r.file);
   if(Array.isArray(header?.members)&&header.members.length){
    const filter=Array.isArray(r.members)&&r.members.length?new Set(r.members.map(Number)):null;
    const selected=header.members.filter(m=>!filter||filter.has(m.index));
    if(selected.length&&(!filter||selected.length===filter.size)&&selected.every(m=>['image','video','audio'].includes(m.kind))){
     const images=selected.filter(m=>m.kind==='image').length,videos=selected.filter(m=>m.kind==='video').length;
     if(images||videos)pictures=images;
    }
   }
  }
  assets.push({tag,shots:shots?.map(Number)??null,pictures});
 }
 const hops=Array.from({length:count},(_,i)=>{
  const active=assets.filter(a=>a.shots===null||a.shots.includes(i+1));
  const pictures=active.reduce((n,a)=>n+(a.pictures??0),0),unknown=active.filter(a=>a.pictures===null).map(a=>a.tag);
  return {hop:i+1,pictures,unknown,overCoreCap:pictures>20,assets:active.map(({tag,pictures})=>({tag,pictures}))};
 });
 return {hops,overCoreCap:hops.some(h=>h.overCoreCap),note:'Header estimate · register schedule (not effective shot.refs). 20 is expanded Core ceiling; plain rows may have lower cap. Native file loading, video slots and voice not verified.'};
}
export async function readRegisterBudget(refPlan,count,fetcher){
 const parsed=typeof refPlan==='string'?JSON.parse(refPlan||'{}'):refPlan;
 const rows=Array.isArray(parsed)?parsed:parsed?.refs??[];
 if(!Array.isArray(rows))throw Error('Invalid register');
 const names=[...new Set(rows.filter(r=>String(r?.source||'').toLowerCase()==='refmod'&&r.file).map(r=>r.file))],headers=new Map();
 if(names.length>64)throw Error('Too many RefMod headers');
 await Promise.all(names.map(async name=>{try{const res=await fetcher('/h3_ref_chain/refmod_inspect?name='+encodeURIComponent(name));const j=await res.json();if(res.ok&&j.ok)headers.set(name,j)}catch{}}));
 return estimateRegisterBudget(parsed,count,headers);
}
export function formatRegisterBudget(report){
 return report.hops.map(h=>'Hop '+h.hop+': '+h.pictures+' / 20 pictures (header estimate)'+(h.overCoreCap?' · OVER CAP / เกินจำนวนภาพ':'')+(h.unknown.length?' · unknown: '+h.unknown.map(t=>'@'+t).join(', '):'')).join('\n')+'\n'+report.note;
}
