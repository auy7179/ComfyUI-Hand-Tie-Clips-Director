/* Production timing: approved nominal seconds, before alignment and overlap.
 * Native table mirrors h3_ref_chain.py at upstream f8ed819. */
export const FRAMES=Object.freeze(Object.fromEntries([124,141,175,192,209,243,260,294,311,328,362,379,413,430,464,481,498,532,549,583,600,617,651,668,702,719].map((f,i)=>[(i+5)+" s",f])));
export function readDuration(text){
 const t=String(text||"").replace(/[๐-๙]/g,c=>String("๐๑๒๓๔๕๖๗๘๙".indexOf(c)));
 const capMatch=[...t.matchAll(/(?:hop\s*ละ\s*(?:ไม่เกิน|สูงสุด)|(?:max(?:imum)?|at most)\s*(?:per\s*hop)?)[\s:]*(\d+)\s*(?:วินาที|วิ|seconds?|secs?|s\b)/gi)];
 const cap=capMatch.length===1?Number(capMatch[0][1]):null;
 const cleaned=capMatch.length===1?t.replace(capMatch[0][0],""):t;
 const matches=[...cleaned.matchAll(/(\d+(?:\.\d+)?)\s*(วินาที|นาที|วิ(?!ธี|ชา|ว)|minutes?\b|mins?\b|seconds?\b|secs?\b|s\b)/gi)];
 if(!matches.length)return null;
 const values=matches.map(m=>Number(m[1])*(/^(?:นาที|min)/i.test(m[2])?60:1));
 const ambiguous=values.length!==1||capMatch.length>1||(cap!==null&&(cap<5||cap>30))||/ต่อ\s*(?:hop|ช็อต|ชอต|คลิป)|(?:per|each)\s+(?:hop|shot|clip)|(?:hop|shot)\s*\d|(?:วินาที|วิ|seconds?|secs?)\s*(?:แรก|สุดท้าย)|\d\s*[-–—]\s*\d|(?:at|from|to)\s+\d|ช่วง\s*\d|(?:ตอน|ที่)\s*\d+\s*(?:วิ|วินาที)/i.test(cleaned);
 if(ambiguous||!Number.isInteger(values[0])||values[0]<5||values[0]>720)return {ambiguous:true,source:t,reason:"Specify one total whole-second duration (5–720 s), not local timing/ranges."};
 return {target:values[0],source:t,...(cap===null?{}:{maxHop:cap})};
}
export function durationOptions(target,nativeLabel="10 s",maxHop=30){
 if(!Number.isInteger(target)||target<5||target>720)return [];
 const native=Object.hasOwn(FRAMES,nativeLabel)?parseInt(nativeLabel):10,out=[];
 for(let hops=1;hops<=24;hops++){
  const seconds=target/hops,label=seconds+" s";
  if(Number.isInteger(seconds)&&seconds<=maxHop&&Object.hasOwn(FRAMES,label))out.push({hops,label,target,frames:FRAMES[label]*hops,nominalSeconds:target});
 }
 return out.sort((a,b)=>Math.abs(parseInt(a.label)-native)-Math.abs(parseInt(b.label)-native)||a.hops-b.hops);
}
export function approveTiming(candidate,option){
 if(!candidate||candidate.ambiguous||!durationOptions(candidate.target,"10 s",candidate.maxHop??30).some(x=>x.hops===option?.hops&&x.label===option?.label))throw Error("Invalid production timing; choose a supported exact nominal option");
 return {target:candidate.target,hops:option.hops,label:option.label,maxHop:candidate.maxHop??30,source:String(candidate.source||"").slice(0,12000)};
}
export function timingFor(state,nativeDuration){
 if(state.timingPending)throw Error("Review and approve Production Timing first");
 const t=state.productionTiming;
 if(!t)return {hops:Number(state.hops),label:nativeDuration,target:null};
 if(Number(state.hops)!==t.hops||!durationOptions(t.target,"10 s",t.maxHop??30).some(x=>x.hops===t.hops&&x.label===t.label))throw Error("Approved timing changed; review Production Timing again");
 return t;
}
export function validateProposalTiming(proposal,timing){
 if(Number(proposal?.shots?.count)!==timing.hops)throw Error("Proposal hop count differs from requested "+timing.hops);
}
export function enforcePlanTiming(doc,timing){
 const obj=typeof doc==="string"?JSON.parse(doc):JSON.parse(JSON.stringify(doc));
 const shots=Array.isArray(obj)?obj:obj?.shots;
 if(!Array.isArray(shots)||shots.length!==timing.hops)throw Error("Plan hop count differs from approved timing");
 if(timing.target==null)return obj;
 for(const [i,sh] of shots.entries()){
  if(!sh||typeof sh!=="object"||Array.isArray(sh))throw Error("Invalid Hop "+(i+1));
  if(sh.duration!=null&&String(sh.duration).trim()&&sh.duration!==timing.label)throw Error("Hop "+(i+1)+" duration "+sh.duration+" conflicts with approved "+timing.label);
  sh.duration=timing.label;
 }
 return obj;
}
