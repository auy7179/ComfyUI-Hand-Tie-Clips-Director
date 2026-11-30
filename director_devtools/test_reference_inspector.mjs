import {readFile} from 'node:fs/promises';
const dataURL=s=>'data:text/javascript;base64,'+Buffer.from(s).toString('base64');
const compilerURL=dataURL(await readFile(new URL('../js/director/reference_compiler.js',import.meta.url),'utf8'));
const m=await import(dataURL((await readFile(new URL('../js/director/reference_inspector.js',import.meta.url),'utf8')).replace("'./reference_compiler.js'",JSON.stringify(compilerURL))));
let n=0;const check=(b,l)=>{if(!b)throw Error(l);n++};
class E{
 constructor(tag){this.tag=tag;this.children=[];this.style={};this.open=false;this.disabled=false;this.value='';this.textContent=''}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 setAttribute(){}
 get options(){return this.children}
}
const doc={createElement:t=>new E(t)};
globalThis.document=doc;
const node={widgets:Object.entries({shot_plan:JSON.stringify({shots:[{beat:'@jay walks'},{beat:'@boot detail',refs:['boot']}]}),ref_plan:JSON.stringify({refs:[{tag:'jay',file:'jay.png',subject:1,retention:'fully_preserved'},{tag:'boot',file:'boot.png',shots:[2]}]}),pin_mech:'motion_context',hop_script:'next',voice_every_hop:'off'}).map(([name,value])=>({name,value}))};
const host=new E('div'),profile=r=>({type:r.tag==='jay'?'identity':'product'});
let calls=0,waiters=[];
const fetcher=path=>{calls++;return new Promise(resolve=>waiters.push(()=>resolve({ok:true,json:async()=>({ok:true,files:path.includes('refmods')?[]:[{name:'jay.png',kind:'image'}]})})))};
const mount=h=>m.mountReferenceInspector(h,node,profile,fetcher);
const parts=h=>{const root=h.children[0],body=root.children[1],[select,refresh,files]=body.children[0].children;return {root,select,refresh,files,status:body.children[1],result:body.children[2]}};
const before=JSON.stringify(node);
mount(host);let p=parts(host);check(!p.root.open&&calls===0,'closed no fetch');
p.root.open=true;p.root.ontoggle();check(calls===0&&p.result.textContent.includes('@jay'),'configured preview no fetch');
p.select.value='2';p.select.onchange();check(p.result.textContent.includes('@boot'),'selected hop');
const pending=p.files.onclick();check(calls===2&&p.files.disabled,'explicit catalog request');
waiters.splice(0).forEach(f=>f());await pending;check(p.status.textContent.includes('catalog checked'),'catalog label');
check(p.result.textContent.includes('Missing from catalog: @boot'),'missing file visible');
check(JSON.stringify(node)===before,'no Native writes');
const pending2=p.files.onclick();check(calls===4,'explicit recheck');
node.widgets.find(x=>x.name==='shot_plan').value=JSON.stringify({shots:[{beat:'detail',refs:['boot']}]});
mount(host);waiters.splice(0).forEach(f=>f());await pending2;
check(p.status.textContent.includes('Configured preview'),'stale catalog not applied');
check(p.select.options.length===1,'new plan displayed');
const pending3=p.files.onclick();const host2=new E('div');mount(host2);const p2=parts(host2);check(p2.status.textContent.includes('Checking'),'remount keeps busy state');
waiters.splice(0).forEach(f=>f());await pending3;mount(host2);
check(p2.status.textContent.includes('catalog checked'),'remount receives async result');
node.widgets.find(x=>x.name==='pin_mech').value='hand_tie';mount(host2);
check(p2.status.textContent.includes('Preview unavailable')&&p2.files.disabled,'unsupported modes no check');
check(calls===6,'no background requests');
console.log('PASS '+n+' inspector mock DOM assertions');
