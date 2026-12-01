/* Creative timing and camera direction, independent of Native frame scheduling.
 * Estimated floors are user-reviewable; never silently compress an impossible plan. */
const ticks=x=>Math.round(Number(x)*10);
const seconds=x=>x/10;
function number(value,min,max,label){
 if(value===''||value==null||!Number.isFinite(Number(value))||Number(value)<min||Number(value)>max)throw Error(label);
 return Number(value);
}
export function estimateSpeech(value){
 const spoken=String(value??'').replace(/<\/?d(?:\s[^>]*)?>/gi,'').replace(/\[[^\]]*\]/g,' ').trim();
 if(!spoken)return {seconds:0,units:0,method:'none'};
 const thai=(spoken.match(/[ก-ฮะ-ๅ]/g)||[]).length;
 let thaiUnits=0,method='word estimate';
 if(thai){
  try{thaiUnits=[...new Intl.Segmenter('th',{granularity:'word'}).segment(spoken)].filter(x=>x.isWordLike&&/[ก-ฮะ-ๅ]/.test(x.segment)).length;method='Thai word estimate'}
  catch{thaiUnits=Math.ceil(thai/4);method='Thai letter approximation'}
  thaiUnits=Math.max(1,thaiUnits);
 }
 const other=(spoken.replace(/[\u0e00-\u0e7f]/g,' ').match(/[\p{L}\p{N}]+(?:['’][\p{L}]+)*/gu)||[]).length;
 const units=thaiUnits+other;
 if(!units)return {seconds:0,units:0,method:'no words detected'};
 const pause=(spoken.match(/\.{3}|…/g)||[]).length*.35+(spoken.match(/~/g)||[]).length*.25;
 return {seconds:Math.ceil((units/2.5+.45+pause)*10)/10,units,method};
}
export function taggedDialogue(value){
 return [...String(value??'').matchAll(/<d(?:\s[^>]*)?>([\s\S]*?)<\/d>/gi)].map(m=>m[1]);
}
export function fitActingBudget(rows,total){
 total=number(total,.5,720,'Invalid total');
 const target=ticks(total);
 if(Math.abs(seconds(target)-total)>1e-7||!Array.isArray(rows)||!rows.length||rows.length>48)throw Error('Invalid acting budget or time grid');
 const data=rows.map((r,i)=>{
  const dur=number(r.duration,.1,720,'Beat '+(i+1)+': invalid duration');
  const action=number(r.actionMin,0,720,'Beat '+(i+1)+': invalid action minimum');
  const dialogue=String(r.dialogue??''),speech=estimateSpeech(dialogue);
  const minimum=Math.max(5,Math.ceil((r.parallel?Math.max(action,speech.seconds):action+speech.seconds)*10-1e-8));
  return {index:i+1,action:String(r.action??''),dialogue,before:ticks(dur),min:minimum,speech:speech.seconds,method:speech.method,parallel:!!r.parallel};
 });
 const required=data.reduce((n,r)=>n+r.min,0),planned=data.reduce((n,r)=>n+r.before,0);
 const format=r=>({...r,before:seconds(r.before),min:seconds(r.min)});
 if(required>target)return {status:'infeasible',target:total,required:seconds(required),shortfall:seconds(required-target),rows:data.map(format)};
 let allocation;
 if(planned===target&&data.every(r=>r.before>=r.min))allocation=data.map(r=>r.before);
 else{
  const spare=target-required,weights=data.map(r=>Math.max(0,r.before-r.min)),weight=weights.reduce((x,y)=>x+y,0);
  const portions=weights.map(w=>spare*(weight?w/weight:1/weights.length));
  const whole=portions.map(Math.floor);
  const remainder=spare-whole.reduce((x,y)=>x+y,0);
  const order=portions.map((v,i)=>({i,f:v-whole[i]})).sort((a,b)=>b.f-a.f||a.i-b.i);
  for(let i=0;i<remainder;i++)whole[order[i].i]++;
  allocation=whole.map((x,i)=>x+data[i].min);
 }
 let pos=0;const out=data.map((r,i)=>{const start=pos;pos+=allocation[i];return {...format(r),start:seconds(start),end:seconds(pos),duration:seconds(allocation[i])}});
 return {status:out.every(r=>r.before===r.duration)?'fits':'proposed',target:total,required:seconds(required),rows:out};
}
export function timedActingRows(value,total){
 const input=String(value??''),out=[];
 const rx=/^(?:[ \t]*\[Shot\s+\d+\][ \t]*)?At[ \t]+(\d{1,2}):(\d{2}(?:\.\d+)?)[ \t]*[-–—][ \t]*(\d{1,2}):(\d{2}(?:\.\d+)?),[ \t]*(.+)$/gim;
 for(const m of input.matchAll(rx)){
  const start=+m[1]*60+ +m[2],end=+m[3]*60+ +m[4];
  if(+m[2]>=60||+m[4]>=60||end<=start)return null;
  out.push({start,end,action:m[5].replace(/<d(?:\s[^>]*)?>[\s\S]*?<\/d>/gi,'').trim(),dialogue:taggedDialogue(m[5]).join(' '),duration:seconds(ticks(end-start)),actionMin:0,parallel:false});
 }
 if(!out.length||input.replace(rx,'').trim()||Math.abs(out[0].start)>.05||Math.abs(out.at(-1).end-total)>.05||out.some((r,i)=>i&&Math.abs(r.start-out[i-1].end)>.05))return null;
 return out;
}
export function budgetGuidance(report){
 if(!report||!['fits','proposed'].includes(report.status))throw Error('Acting budget does not fit');
 return 'Creative acting time budget (estimated seconds, not Hop allocation or Native frames). Preserve exact dialogue and action order. If too short, ask for revision rather than speeding up.\n'+report.rows.map(r=>'Beat '+r.index+' ['+r.start.toFixed(1)+'–'+r.end.toFixed(1)+']: '+r.action+(r.dialogue?' | Dialogue: '+r.dialogue:'')).join('\n');
}
export const CAMERA_SIZES=['extreme wide','wide','full','medium','medium close-up','close-up','extreme close-up','detail'];
export const CAMERA_MOVES=['hold','push in','pull back','pan','tilt','truck','track','arc','orbit','crane','rack focus','handheld'];
export const CAMERA_ANGLES=['eye level','low angle','high angle','over shoulder','profile','POV','top down'];
export const CAMERA_SPEEDS=['slow','smooth','fast','snap'];
export const CAMERA_FOCUS=['hold focus','track target','rack to target','shallow depth','deep focus'];
export function validateCameraBuild(cards,total,{take='auto',staticCamera=false}={}){
 total=number(total,.5,720,'Invalid camera total');
 if(!Array.isArray(cards)||!cards.length||cards.length>8)throw Error('Add 1–8 camera cards');
 let cursor=0;
 const rows=cards.map((r,i)=>{
  const dur=number(r.duration,.5,total,'Camera card '+(i+1)+': invalid duration');
  if(Math.abs(seconds(ticks(dur))-dur)>1e-7)throw Error('Use 0.1s increments');
  for(const [k,list] of [['size',CAMERA_SIZES],['move',CAMERA_MOVES],['angle',CAMERA_ANGLES],['speed',CAMERA_SPEEDS],['focus',CAMERA_FOCUS]])if(!list.includes(r[k]))throw Error('Camera card '+(i+1)+': invalid '+k);
  const join=r.join;
  if(!['continue','cut'].includes(join)||(!i||take==='continuous')&&join==='cut')throw Error('Camera card '+(i+1)+': cut conflicts with take');
  if(staticCamera&&r.move!=='hold'&&r.move!=='rack focus')throw Error('Static camera: movement not allowed');
  const target=String(r.target??'').trim(),reason=String(r.reason??'').trim(),preset=String(r.preset??'');
  if(!target||!reason||target.length>100||reason.length>140||preset.length>150||/[\r\n]/.test(target+reason+preset))throw Error('Camera card '+(i+1)+': target and purpose required (single line)');
  if(i&&join==='continue'&&['hold','rack focus'].includes(r.move)){
   const prev=cards[i-1];if(prev.size!==r.size||prev.angle!==r.angle)throw Error('Camera card '+(i+1)+': reframe needs a move or permitted cut');
  }
  const start=cursor;cursor+=ticks(dur);
  return {duration:dur,start:seconds(start),end:seconds(cursor),size:r.size,move:r.move,angle:r.angle,speed:r.speed,focus:r.focus,join,target,reason,preset};
 });
 if(cursor!==ticks(total)||Math.abs(seconds(ticks(total))-total)>1e-7)throw Error('Camera total '+seconds(cursor)+'s; required '+total+'s');
 return {total,take,staticCamera,rows};
}
export function cameraGuidance(plan){
 return 'Camera direction (local nominal time; not Native Hop joins). Preserve acting, dialogue, prop state and REFS. Explicit card fields take priority over optional catalog cues. '+plan.rows.map((r,i)=>'['+r.start.toFixed(1)+'–'+r.end.toFixed(1)+'] '+(i===0?'Open':r.join==='cut'?'Cut':'Continue')+' '+r.size+', '+r.angle+', '+r.move+' ('+r.speed+'), '+r.focus+' on '+r.target+'; '+r.reason+(r.preset?' [catalog: '+r.preset+']':'')).join(' | ');
}
