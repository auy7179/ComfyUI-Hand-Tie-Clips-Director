import {readFile} from 'node:fs/promises';
const api=await import('data:text/javascript;base64,'+Buffer.from(await readFile(new URL('../js/director/preset_intelligence.js',import.meta.url))).toString('base64'));
let count=0;const check=(b,l)=>{if(!b)throw Error(l);count++};const rejects=(f,l)=>{let failed=false;try{f()}catch{failed=true}check(failed,l)};
const pool=[{key:'c',category:'camera',id:'tracking',label:'Tracking',rule:'slow camera'},{key:'l',category:'light',id:'blue',label:'Blue',rule:'cool shadow'},{key:'w',category:'light',id:'warm',label:'Warm',rule:'warm light'},{key:'e',category:'explicit',id:'mirror',label:'Mirror'},{key:'m',category:'camera',id:'vertical_stack',label:'Vertical Stack'}];
const short=api.shortlist(pool,'horror mirror',{cast:1,hops:3});
check(short.some(p=>p.category==='camera')&&short.some(p=>p.category==='light'),'coverage');check(!short.some(p=>['e','m'].includes(p.key)),'domain and cast');
const items=api.parseDirections('[[DIR:global|light|preset|l|cool]][[DIR:2|camera|custom|Slow push in|reason]][[DIR:3|light|auto||none]][[DIR:2|light|preset|c|bad]]',short,3,'global',true);
check(items.length===3,'scoped parse and category validation');check(api.parseDirections('[[DIR:3|light|auto||x]]',short,3,'global',false).length===0,'scope guard');
const s={hops:3,presets:{global:[pool[2],pool[0]]},directionPolicy:{},dialModes:{}};
const next=api.applyDirectionRows(s,items,short,p=>({...p}));const updated={...s,...next};
check(s.presets.global[0].key==='w','immutable');check(api.effectivePresets(updated,'1').some(p=>p.key==='l'),'global replacement');check(!api.effectivePresets(updated,'2').some(p=>p.category==='camera'),'custom masks global');check(api.customRules(updated,'2')[0].includes('Slow push in'),'custom rules');check(!api.effectivePresets(updated,'3').some(p=>p.category==='light'),'auto masks global');
const locked={...updated,directionPolicy:{global:{light:{kind:'override',locked:true}}}};
rejects(()=>api.applyDirectionRows(locked,[items[0]],short,p=>p),'lock');rejects(()=>api.catalogEntry(short,'c','light','tracking'),'identity');


const perf={motion:['Slow','Freeze'],energy:['Calm','Charged']};
const performance=api.parseDirections('[[PERF:1|motion|Slow|walk]][[PERF:3|motion|Freeze|fear]][[PERF:2|energy|Invalid|x]]',short,3,'global',true,perf);
check(performance.length===2,'scoped performance validation');
const perfState=api.applyDirectionRows({...updated,fixes:{global:{energy:'Calm'}}},performance,short,p=>p,perf);
check(perfState.fixes['1'].motion==='Slow'&&perfState.fixes['3'].motion==='Freeze'&&perfState.fixes.global.energy==='Calm','scoped FIX isolation');
rejects(()=>api.applyDirectionRows({...updated,directionPolicy:{'1':{'fix:motion':{locked:true}}}},[performance[0]],short,p=>p,perf),'performance lock');

const stackPool=[{key:"five",id:"5",category:"camera"},{key:"one",id:"1",category:"camera"},{key:"four",id:"4",category:"camera"},{key:"coat",id:"a",category:"wardrobe"},{key:"shirt",id:"b",category:"wardrobe"}];
const structured={scope:"2",category:"camera",kind:"preset",keys:["five","one","four"],mode:"sequence",subjects:[],reason:"camera progression",text:"",value:""};
const stack=api.parseStructuredDirections([structured],stackPool,3,"global",true,{});
const stackResult=api.applyDirectionRows({hops:3},stack,stackPool,p=>p);
check(stackResult.presets["2"].map(p=>p.id).join()==="5,1,4"&&stackResult.dialModes["2"].camera==="sequence","ordered camera stack");
rejects(()=>api.applyDirectionRows({hops:3},[{...stack[0],items:[]}],stackPool,p=>p),"empty stack not resurrected");
const split=api.parseStructuredDirections([{...structured,category:"wardrobe",keys:["coat","shirt"],mode:"split",subjects:["nont","jay"]}],stackPool,3,"global",true,{},["jay","nont"]);
const splitResult=api.applyDirectionRows({hops:3},split,stackPool,p=>p);
check(splitResult.presets["2"][0].directorSubject==="nont"&&splitResult.presets["2"][1].directorSubject==="jay","explicit subject order");
rejects(()=>api.parseStructuredDirections([{...structured,category:"wardrobe",keys:["coat","shirt"],mode:"split",subjects:["ghost","jay"]}],stackPool,3,"global",true,{},["jay","nont"]),"unknown subject");
rejects(()=>api.parseStructuredDirections([],stackPool,3,"global",true,{}),"no fake fallback");
const addResult=api.applyDirectionRows({hops:3,presets:{global:[stackPool[0]]}},[{...stack[0],items:[stack[0].items[1]],inheritance:"add"}],stackPool,p=>p);
check(api.effectivePresets({...addResult,hops:3},"2").map(p=>p.id).join()==="5,1","global add order");
console.log('PASS '+count+' preset assertions');
