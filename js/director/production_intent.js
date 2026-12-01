/* Production timing: approved nominal seconds, before alignment and overlap.
 * Native table mirrors h3_ref_chain.py at upstream f8ed819. */
export const FRAMES=Object.freeze(Object.fromEntries([124,141,175,192,209,243,260,294,311,328,362,379,413,430,464,481,498,532,549,583,600,617,651,668,702,719].map((f,i)=>[(i+5)+" s",f])));
export function readDuration(text){
 const source=String(text||"");
 const t=source.replace(/[๐-๙]/g,c=>String("๐๑๒๓๔๕๖๗๘๙".indexOf(c))).replace(/(?:ฮอป|ฮอพ|ฮ็อป|ฮ็อพ|ฮอบ|ฮ็อบ)/g,"Hop");
 // Recognize per-Hop ceilings before collecting total and local durations.
 const unit="(?:วินาที|วิ(?!ธี|ชา|ว)|seconds?\\b|secs?\\b|s\\b)";
 const number="(\\d+(?:\\.\\d+)?)";
 const prefix="(?:(?:แต่ละ\\s*hop|hop\\s*ละ|ต่อ\\s*hop)\\s*(?:ไม่เกิน|สูงสุด)|(?:each|per)\\s*hop\\s*(?:max(?:imum)?|at most|no more than|not exceed(?:ing)?)|(?:max(?:imum)?|at most)\\s*per\\s*hop)";
 const suffix="(?:ไม่เกิน|สูงสุด|at most|no more than|not exceed(?:ing)?)\\s*";
 const caps=new RegExp(prefix+"[\\s:]*"+number+"\\s*"+unit+"|"+suffix+number+"\\s*"+unit+"\\s*(?:ต่อ\\s*hop|(?:per|each)\\s*hop|/\\s*hop)","gi");
 if(/\d+\.\d+\s*นาที\s*ครึ่ง/.test(t))return {ambiguous:true,source,reason:"Specify one total duration."};
 const capMatch=[...t.matchAll(caps)];
 const cap=capMatch.length===1?Number(capMatch[0][1]??capMatch[0][2]):null;
 const cleaned=t.replace(caps,"").replace(/(\d+)\s*นาที\s*ครึ่ง/g,(_,n)=>String(Number(n)*60+30)+" วินาที").replace(/ครึ่ง\s*นาที/g,"30 วินาที").replace(/นาที\s*ครึ่ง/g,"90 วินาที");
 const matches=[...cleaned.matchAll(/(\d+(?:\.\d+)?)\s*(วินาที|นาที|วิ(?!ธี|ชา|ว)|minutes?\b|mins?\b|seconds?\b|secs?\b|s\b)/gi)];
 if(!matches.length)return capMatch.length?{ambiguous:true,source,reason:"Specify the total duration as well as Max Hop."}:null;
 const values=matches.map(m=>Number(m[1])*(/^(?:นาที|min)/i.test(m[2])?60:1));
 const ambiguous=values.length!==1||capMatch.length>1||(cap!==null&&(!Number.isInteger(cap)||cap<5||cap>30))||/(?:ไม่เกิน|สูงสุด|\bmax(?:imum)?\b|\bat most\b|\bno more than\b)\s*\d|ต่อ\s*(?:hop|ช็อต|ชอต|คลิป)|(?:per|each)\s+(?:hop|shot|clip)|(?:hop|shot)\s*\d|(?:วินาที|วิ|seconds?|secs?)\s*(?:แรก|สุดท้าย)|\d\s*[-–—]\s*\d|(?:at|from|to)\s+\d|ช่วง\s*\d|(?:ตอน|ที่)\s*\d+\s*(?:วิ|วินาที)/i.test(cleaned);
 if(ambiguous||!Number.isInteger(values[0])||values[0]<5||values[0]>720)return {ambiguous:true,source,reason:"Specify one total whole-second duration (5–720 s), not local timing/ranges."};
 return {target:values[0],source,...(cap===null?{}:{maxHop:cap})};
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
 return {target:candidate.target,hops:option.hops,label:option.label,maxHop:candidate.maxHop??30,source:String(candidate.source||"").slice(0,12000),...(["exact","approximate","maximum"].includes(candidate.interpretation)?{interpretation:candidate.interpretation,evidence:String(candidate.evidence||""),capEvidence:String(candidate.capEvidence||"")}: {})};
}
export function timingFor(state,nativeDuration){
 if(state.timingPending)throw Error("Review and approve Production Timing first");
 const t=state.productionTiming;
 if(!t)return {hops:Number(state.hops),label:nativeDuration,target:null};
 if(Array.isArray(t.durations)){if(Number(state.hops)!==t.hops||t.durations.length!==t.hops)throw Error("Approved timing changed; review Production Timing again");approveAdaptive(t,t.durations);return t}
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
  const label=timing.durations?.[i]??timing.label;
  if(!Object.hasOwn(FRAMES,label))throw Error("Hop "+(i+1)+": invalid approved duration");
  if(sh.duration!=null&&String(sh.duration).trim()&&sh.duration!==label)throw Error("Hop "+(i+1)+" duration "+sh.duration+" conflicts with approved "+label);
  sh.duration=label;
 }
 return obj;
}

/* Preview 3 alpha: explicit nominal duration contract. No renderer mutation. */
export function adaptiveCounts(candidate,nativeLabel="10 s"){
 if(!candidate||candidate.ambiguous||!Number.isInteger(candidate.target)||candidate.target<5||candidate.target>720)return [];
 const cap=candidate.maxHop??30;if(!Number.isInteger(cap)||cap<5||cap>30)return [];
 const preferred=Object.hasOwn(FRAMES,nativeLabel)?parseInt(nativeLabel):10;
 return Array.from({length:24},(_,i)=>i+1).filter(n=>n*5<=candidate.target&&n*cap>=candidate.target).sort((a,b)=>Math.abs(candidate.target/a-preferred)-Math.abs(candidate.target/b-preferred)||a-b);
}
export function approveAdaptive(candidate,labels){
 if(!Array.isArray(labels)||!adaptiveCounts(candidate).includes(labels.length))throw Error("Invalid adaptive Hop count");
 if(labels.some(x=>typeof x!=="string"||!Object.hasOwn(FRAMES,x)||parseInt(x)> (candidate.maxHop??30)))throw Error("Unsupported duration or Max Hop exceeded");
 if(labels.reduce((a,x)=>a+parseInt(x),0)!==candidate.target)throw Error("Hop durations must add up to target nominal seconds");
 if(candidate.hopCount!=null&&candidate.hopCount!==labels.length)throw Error("Adaptive Hop count changed");
 return {mode:"adaptive",target:candidate.target,hops:labels.length,durations:[...labels],maxHop:candidate.maxHop??30,source:String(candidate.source||"").slice(0,12000),...(["exact","approximate","maximum"].includes(candidate.interpretation)?{interpretation:candidate.interpretation,evidence:String(candidate.evidence||""),capEvidence:String(candidate.capEvidence||"")}: {})};
}
export function timingSummary(t){
 if(Array.isArray(t?.durations))return t.durations.join(" + ")+" = "+t.target+" s nominal";
 return t?.hops+" × "+t?.label+(t?.target!=null?" = "+t.target+" s nominal":"");
}
export function estimateAdaptive(t,overlapLabel){
 const overlap={"0.2 s":5,"0.9 s":22,"1.6 s":39}[overlapLabel];
 if(overlap===undefined||!Array.isArray(t?.durations)||t.durations.some(x=>!Object.hasOwn(FRAMES,x)))return null;
 const frames=t.durations.reduce((a,x)=>a+FRAMES[x],0);
 return {frames,seconds:frames/24,continuousFrames:frames-overlap*(t.durations.length-1),continuousSeconds:(frames-overlap*(t.durations.length-1))/24,overlap};
}
