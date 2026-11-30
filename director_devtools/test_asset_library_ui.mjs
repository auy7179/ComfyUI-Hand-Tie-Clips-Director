import {readFile} from 'node:fs/promises';
const url=s=>'data:text/javascript;base64,'+Buffer.from(s).toString('base64');
const src=async p=>readFile(new URL('../js/director/'+p,import.meta.url),'utf8');
const compiler=url(await src('reference_compiler.js'));
const model=url((await src('asset_library_model.js')).replace("'./reference_compiler.js'",JSON.stringify(compiler)));
const tx=url(await src('native_transaction.js'));
const m=await import(url((await src('asset_library.js')).replace("'./asset_library_model.js'",JSON.stringify(model)).replace("'./native_transaction.js'",JSON.stringify(tx))));
let n=0;const check=(v,l)=>{if(!v)throw Error(l);n++};const reject=(fn,l)=>{let ok=false;try{fn()}catch{ok=true}check(ok,l)};
class E{
 constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.listeners={};this.value='';this.textContent='';this.disabled=false;this.checked=false;this.parent=null;this._connected=false;}
 append(...nodes){for(const e of nodes){e.parent=this;this.children.push(e);if(this.tag==='select'&&this.children.length===1)this.value=e.value}}
 replaceChildren(...nodes){for(const e of this.children)e.parent=null;this.children=[];this.append(...nodes)}
 setAttribute(k,v){this[k]=v}
 addEventListener(k,fn){this.listeners[k]=fn}
 get isConnected(){return this._connected||!!this.parent?.isConnected}
 remove(){if(this.parent){this.parent.children=this.parent.children.filter(x=>x!==this);this.parent=null}}
 showModal(){this.open=true}
 close(){this.open=false;this.listeners.close?.()}
 focus(){}
}
const body=new E('body'),head=new E('head');body._connected=head._connected=true;
const doc={body,head,createElement:t=>new E(t),createTextNode:t=>Object.assign(new E('#text'),{textContent:t}),getElementById:()=>null};
globalThis.document=doc;
const walk=(e,fn)=>[...(fn(e)?[e]:[]),...e.children.flatMap(x=>walk(x,fn))];
const button=(e,t)=>walk(e,x=>x.tag==='button'&&x.textContent===t)[0];
const settle=async()=>{for(let i=0;i<12;i++)await Promise.resolve()};
let native={ref_plan:'{"refs":[],"subjects":{}}',shot_plan:'',prompt:'',swap_script:'',master_audio_file:'song.wav'};
const base={...native};const read=()=>({...native});
let writes=0,loads=0,pending=[],busy=false,confirmed=true;
const data=[{id:'jay',tag:'jay',name:'JAY',role:'subject',file:'jay.png',voice:'jay.wav'},{id:'coat',tag:'coat',name:'Black Rabbit',file:'coat.png',role:'subject'}];
const adapter={read,write:raw=>{writes++;native.ref_plan=raw},profile:r=>r.tag==='coat'?{type:'wardrobe',profileKnown:true}:{},assertReady:()=>{if(busy)throw Error('busy')},confirm:()=>confirmed,load:()=>{loads++;return new Promise(resolve=>pending.push(resolve))},thumb:()=>'/thumb',edit:()=>{},openPreset:()=>{},openBible:()=>{},openRefmod:()=>{}};
const finish=async()=>{pending.splice(0).forEach(f=>f(data));await settle()};
m.openAssetLibrary(adapter);let d=body.children[0];
check(loads===1&&writes===0,'open only reads');
await finish();check(walk(d,x=>x.className==='dal-tile').length===2,'library grid');
check(writes===0,'load no writes');
const pick=tag=>walk(d,x=>x.className==='dal-tile'&&x.children.some(y=>y.textContent.startsWith('@'+tag+' ')))[0].onclick();
pick('jay');check(!!button(d,'Use in REFS / เพิ่ม'),'use action');
confirmed=false;button(d,'Use in REFS / เพิ่ม').onclick();check(loads===1&&writes===0,'cancel no action');
confirmed=true;button(d,'Use in REFS / เพิ่ม').onclick();check(loads===2,'fresh catalog before attach');
await finish();check(JSON.parse(native.ref_plan).refs[0].tag==='jay'&&writes===1,'attach confirmed');
check(native.master_audio_file===base.master_audio_file,'master audio untouched');
check(!!button(d,'Detach / ถอดจาก REFS'),'active status');
pick('coat');const owner=walk(d,x=>x['aria-label']==='Assigned to active character')[0];owner.value='1';
button(d,'Use in REFS / เพิ่ม').onclick();native.shot_plan='{"shots":[{"beat":"changed"}]}';await finish();
check(writes===1,'stale native plan refused');
pick('coat');walk(d,x=>x['aria-label']==='Assigned to active character')[0].value='1';
busy=true;button(d,'Use in REFS / เพิ่ม').onclick();check(loads===3&&writes===1,'busy refused');
busy=false;button(d,'Use in REFS / เพิ่ม').onclick();d.close();await finish();check(writes===1,'closed dialog cancels pending action');
const before=read();let fail=true;const broken={read,write:raw=>{native.ref_plan=fail?'wrong':raw;fail=false}};
reject(()=>m.commitAssetChange(broken,before,{raw:'new'}),'readback rejects');
check(native.ref_plan===before.ref_plan,'rollback restores old ref');
native={...before};const sideEffect={read,write:raw=>{native.ref_plan=raw;native.master_audio_file='wrong'}};
let rollback=false;try{m.commitAssetChange(sideEffect,before,{raw:'new'})}catch(e){rollback=e.message.includes('ROLLBACK NOT VERIFIED')}
check(rollback,'other widget change not silently accepted');
console.log('PASS '+n+' asset library UI/transaction assertions');
