import {readFile} from 'node:fs/promises';
const load=async p=>import('data:text/javascript;base64,'+Buffer.from(await readFile(new URL(p,import.meta.url))).toString('base64'));
const m=await load('../js/director/production_intent.js'),router=await load('../js/director/director_orchestrator.js');
let count=0;const check=(x,label)=>{if(!x)throw Error(label);count++};const reject=(f,l)=>{let b=false;try{f()}catch{b=true}check(b,l)};
for(const [t,n] of [["TVC เจย์โฆษณาน้ำหอม 20 วิ แบบหรูหรา",20],["คลิป 20วิแบบหรู",20],["คลิป ๑ นาที",60],["2 minutes",120],["20 seconds",20],["20 วินาที",20]])check(m.readDuration(t)?.target===n,t);
check(m.readDuration("แสงอุ่น")===null,"no duration");check(m.readDuration("20-30 วิ").ambiguous,"range");check(m.readDuration("10 วิ ต่อ hop").ambiguous,"per hop");check(m.readDuration("20 วิ และ 5 วิ").ambiguous,"multiple");check(m.readDuration("1.5 seconds").ambiguous,"fraction");
const opts=m.durationOptions(20);check(opts[0].hops===2&&opts[0].label==="10 s","default 2 x 10");check(opts.some(x=>x.hops===1&&x.label==="20 s"),"single");check(opts.some(x=>x.hops===4&&x.label==="5 s"),"four");check(m.durationOptions(31).length===0,"unrepresentable equal duration");
const t=m.approveTiming(m.readDuration("20 วิ"),opts[0]);check(m.timingFor({hops:2,productionTiming:t},"10 s").target===20,"approved");reject(()=>m.timingFor({hops:1,productionTiming:t},"10 s"),"changed hop");reject(()=>m.timingFor({hops:1,timingPending:{target:20}},"10 s"),"pending");
check(m.enforcePlanTiming({shots:[{beat:"A"},{beat:"B"}]},t).shots.every(x=>x.duration==="10 s"),"explicit durations");reject(()=>m.enforcePlanTiming({shots:[{duration:"5 s"},{}]},t),"wrong duration");reject(()=>m.enforcePlanTiming({shots:[{}]},t),"wrong count");reject(()=>m.validateProposalTiming({shots:{count:1}},t),"wrong proposal");m.validateProposalTiming({shots:{count:2}},t);count++;
check(router.chooseRoute("[[ROUTE:standard]]",{hops:1,existingShots:0,duration:"20 s",nativeDuration:"10 s"}).route==="write","native duration mismatch");

const cap=m.readDuration("ความยาวรวม 30 วินาที แบ่ง Hop ละไม่เกิน 12 วินาที");
check(cap.target===30&&cap.maxHop===12&&!cap.ambiguous,"Thai cap");
const capOpts=m.durationOptions(cap.target,"10 s",cap.maxHop);
check(capOpts[0].hops===3&&capOpts.every(x=>parseInt(x.label)<=12),"cap options");
reject(()=>m.approveTiming(cap,{hops:2,label:"15 s"}),"reject above cap");
check(router.chooseRoute("[[ROUTE:standard]]",{hops:1,existingShots:0,requiresWrite:true}).route==="write","subject/phase guard");
console.log('PASS '+count+' production timing assertions');
