/* Reviewable planning data; no native or media mutations. */
import {validateCameraBuild,fitActingBudget} from './performance_planning.js';
export function parseCreativeJSON(value){
 if(typeof value!=='string'||value.length>60000)throw Error('Invalid AI planning response');
 let t=value.trim();if(t.startsWith('```')&&t.endsWith('```'))t=t.slice(t.indexOf('\n')+1,-3).trim();
 const obj=JSON.parse(t);if(!obj||typeof obj!=='object'||Array.isArray(obj))throw Error('Expected planning JSON object');return obj;
}
export function validateCreativeTiming(obj,source){
 if(!obj||typeof obj!=='object'||!['exact','approximate','maximum','unclear'].includes(obj.kind))throw Error('Unknown timing intent');
 if(obj.kind==='unclear'||obj.total===null)return null;
 if(!Number.isInteger(obj.total)||obj.total<5||obj.total>720||obj.maxHop!==null&&(!Number.isInteger(obj.maxHop)||obj.maxHop<5||obj.maxHop>30))throw Error('Unsupported total or Max Hop');
 const evidence=String(obj.evidence||'').trim(),capEvidence=String(obj.capEvidence||'').trim();
 if(!evidence||!source.includes(evidence)||obj.maxHop!==null&&(!capEvidence||!source.includes(capEvidence)))throw Error('Timing must cite literal evidence in brief');
 return {target:obj.total,source,...(obj.maxHop===null?{}:{maxHop:obj.maxHop}),interpretation:obj.kind,evidence,capEvidence};
}
export function validateCreativeCamera(obj,total,take,catalog){
 if(!obj||!Array.isArray(obj.rows)||typeof obj.staticCamera!=='boolean')throw Error('Invalid AI camera draft');
 const p=validateCameraBuild(obj.rows,total,{take,staticCamera:obj.staticCamera});
 const keys=new Set(catalog.filter(x=>x.category==='camera'&&!x.metadataOnly).map(x=>String(x.key)));
 if(p.rows.some(r=>r.preset&&!keys.has(r.preset)))throw Error('Unknown camera preset key');
 return p;
}
export function validateCreativeBudget(obj,total){
 if(!obj||!Array.isArray(obj.rows)||!obj.rows.length||obj.rows.length>48)throw Error('Invalid AI acting budget');
 const rows=obj.rows.map(r=>{
  if(!r||typeof r.action!=='string'||!r.action.trim()||r.action.length>1000||typeof r.dialogue!=='string'||r.dialogue.length>1000||typeof r.parallel!=='boolean'||typeof r.actionMin!=='number'||r.actionMin<.1||typeof r.duration!=='number')throw Error('Invalid acting beat: action, dialogue, action minimum, proposed seconds and parallel required');
  return {action:r.action,dialogue:r.dialogue,duration:r.duration,actionMin:r.actionMin,parallel:r.parallel};
 });
 const report=fitActingBudget(rows,total);
 return {rows,report};
}
const normalize=v=>String(v??'').toLowerCase().replace(/[_-]/g,' ').replace(/\s+/g,' ').trim();
const moves={"hold":/\b(?:hold|static|stationary|locked off|fixed camera)\b/,"push in":/\b(?:push(?:es)? in|dolly in|push(?:es)? toward)\b/,"pull back":/\b(?:pull(?:s)? back|dolly out|pull away)\b/,"pan":/\bpan(?:s|ning)?\b/,"tilt":/\btilt(?:s|ing)?\b/,"truck":/\b(?:truck|lateral slide)\b/,"track":/\b(?:track(?:ing|s)?|follow(?:s|ing)?)\b/,"arc":/\barc(?:s|ing)?\b/,"orbit":/\borbit(?:s|ing)?\b/,"crane":/\bcrane\b/,"rack focus":/\b(?:rack(?:s)? focus|focus shift)\b/,"handheld":/\bhandheld\b/};
const sizes={"extreme wide":/\bextreme wide\b/,"wide":/\b(?:wide|establishing)\b/,"full":/\b(?:full shot|full body)\b/,"medium":/\bmedium\b/,"medium close-up":/\bmedium close up\b/,"close-up":/\bclose up\b/,"extreme close-up":/\bextreme close up\b/,"detail":/\b(?:detail shot|insert shot|macro)\b/};
export function auditCamera(shot,plan){
 if(!plan?.rows?.length)return [];
 const rawBeat=String(shot?.beat||shot?.prose||'').replace(/<d(?:\s[^>]*)?>[\s\S]*?<\/d>/gi,'');const beat=normalize(rawBeat);
 const framing=normalize(shot?.directives?.framing),motion=normalize(shot?.directives?.camera),out=[];
 for(const [i,r] of plan.rows.entries()){
  if(!sizes[r.size]?.test(beat)&&!(plan.rows.length===1&&sizes[r.size]?.test(framing)))out.push('Camera beat '+(i+1)+': shot size not explicit ('+r.size+')');
  if(!moves[r.move]?.test(beat)&&!(plan.rows.length===1&&moves[r.move]?.test(motion)))out.push('Camera beat '+(i+1)+': motion not explicit ('+r.move+')');
 }
 if(plan.staticCamera&&Object.entries(moves).some(([k,rx])=>!['hold','rack focus'].includes(k)&&rx.test(motion)))out.push('Static camera conflicts with Native motion directive '+motion);
 if(/\b(?:static|stationary|locked off|fixed camera)\b/.test(motion+' '+beat)&&/\b(?:push(?:es)? in|pull(?:s)? back|dolly in|dolly out)\b/.test(motion+' '+beat)&&plan.staticCamera)out.push('Review conflicting static and moving camera language');
 if(plan.rows.length>1&&!/\b\d{1,2}:\d{2}(?:\.\d+)?\s*[-–—]\s*\d{1,2}:\d{2}|\b\d+(?:\.\d+)?\s*[-–—]\s*\d+(?:\.\d+)?\s*s\b/.test(rawBeat))out.push('Multiple camera phases lack explicit local ranges');
 if(plan.take==='continuous'&&/\[shot\s+[2-9]\d*\]/i.test(beat))out.push('Continuous camera plan has internal cut markers');
 if(plan.rows.some(r=>r.join==='cut')&&!/\[shot\s+[2-9]\d*\]/i.test(beat))out.push('Camera plan requests internal cut; no explicit cut marker');
 return [...new Set(out)];
}
export function reviewActingNotes(obj){
 if(!obj||!Array.isArray(obj.issues)||obj.issues.length>24)throw Error('Invalid continuity review');
 return obj.issues.map(r=>{if(!r||!Number.isInteger(r.hop)||r.hop<1||r.hop>24||!['prop','eyeline','acting','timing','voice','camera','continuity'].includes(r.kind)||typeof r.evidence!=='string'||!r.evidence.trim()||r.evidence.length>600||typeof r.suggestion!=='string'||!r.suggestion.trim()||r.suggestion.length>600)throw Error('Invalid continuity finding');return {hop:r.hop,kind:r.kind,evidence:r.evidence,suggestion:r.suggestion}});
}
