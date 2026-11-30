/* Optional, read-only configured-reference inspector. Uses existing Native
 * catalogs only on explicit user request. Never writes a node or queues a job. */
import {compileReferenceFacts,inspectMotionContext} from './reference_compiler.js';
const views=new WeakMap(),states=new WeakMap();
const el=(tag,text)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;return e};
const set=(e,t)=>{if(e.textContent!==t)e.textContent=t};
const widget=(node,key)=>String(node.widgets?.find(w=>w.name===key)?.value??'');
function snapshot(node){
 const w=k=>widget(node,k);
 return {shot:w('shot_plan'),ref:w('ref_plan'),context:{pin_mech:w('pin_mech'),hop_script:w('hop_script'),voice_every_hop:w('voice_every_hop'),start_image_file:w('start_image_file'),master_audio_file:w('master_audio_file'),swap:!!w('swap_script').trim(),globalVoices:['voice_file','voice_2_file','voice_3_file'].map(w)}};
}
function formatTags(tags){return tags.length?tags.map(t=>'@'+t).join(' → '):'—'}
function state(node){let s=states.get(node);if(!s){s={open:false,hop:1,stamp:null,catalog:null,result:null,busy:false,seq:0};states.set(node,s)}return s}
async function listing(fetcher,query){
 const res=await fetcher('/h3_ref_chain/files'+query);
 if(!res.ok)throw Error('Native catalog unavailable (HTTP '+res.status+')');
 const data=await res.json();if(!data.ok||!Array.isArray(data.files))throw Error('Native catalog unavailable');
 return data.files;
}
export function mountReferenceInspector(host,node,profileFor,fetcher){
 let view=views.get(host);const s=state(node);
 if(!view){
  const root=el('details');root.open=s.open;root.className='d302-ref-inspector';root.style.minWidth='0';
  const summary=el('summary','Hop Inspector / ตรวจภาพและเสียงตาม Hop'),body=el('div');body.style.cssText='display:flex;flex-direction:column;gap:5px;padding:6px 0';
  const tools=el('div');tools.style.cssText='display:flex;gap:5px;flex-wrap:wrap;align-items:center';
  const select=el('select');select.className='h3e-select';select.setAttribute('aria-label','Inspect Hop');
  const refresh=el('button','Refresh / อ่านแผน');refresh.type='button';refresh.className='h3e-btn';
  const check=el('button','Check files / ตรวจไฟล์');check.type='button';check.className='h3e-btn';
  const status=el('small'),result=el('div');result.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;line-height:1.5';
  tools.append(select,refresh,check);body.append(tools,status,result);root.append(summary,body);host.append(root);
  view={root,select,refresh,check,status,result,profileFor,fetcher};views.set(host,view);
  const show=()=>{
   view.renderedResult=s.result;view.renderedBusy=s.busy;
   if(s.busy){view.check.disabled=true;set(status,'Checking Native file catalogs…');return}
   const report=s.result;
   view.select.disabled=!report?.supported;view.check.disabled=!view.fetcher||!report?.supported;
   if(!report){set(status,'Read-only · refresh after editing Native plan');set(result,'');return}
   if(!report.supported){set(status,'Preview unavailable / '+report.reason);set(result,'');return}
   const n=report.hops.length;
   if(select.options.length!==n){select.replaceChildren();for(let i=1;i<=n;i++){const o=el('option','Hop '+i);o.value=String(i);select.append(o)}}
   s.hop=Math.max(1,Math.min(n,s.hop));select.value=String(s.hop);
   const h=report.hops[s.hop-1];
   set(status,report.certainty==='catalog-preview'?'Native catalog checked · not decoded / ยังไม่โหลดสื่อ':'Configured preview · files not checked / ยังไม่ตรวจไฟล์');
   const lines=['Selection / การเลือก: '+h.mode,'Candidate visual row order: '+formatTags(h.visualTags),'Voice candidates: '+formatTags(h.voiceTags)+' · global configured '+h.globalVoiceCount,'Voice gate: '+h.voiceGate+' (not guaranteed audio output)'];
   if(h.unknownTags.length)lines.push('Unknown tags: '+formatTags(h.unknownTags));
   if(h.absentVisualTags.length)lines.push('Missing from catalog: '+formatTags(h.absentVisualTags));
   if(h.mode==='restart-fallback')lines.push('Restart fallback may carry unrelated identities. Review before render.');
   if(h.expandedMediaUnknown||h.videoAudioUnknown)lines.push('RefMod expansion / video soundtrack / actual Picture & Audio numbering require Native render verification.');
   for(const d of report.diagnostics)lines.push('@'+d.tag+': '+d.message);
   set(result,lines.join('\n'));
  };
  const compute=(force=false)=>{
   const current=snapshot(node),stamp=JSON.stringify(current);
   if(stamp!==s.stamp){s.stamp=stamp;s.catalog=null;s.result=null;s.seq++;s.busy=false;force=true}
   if(force||!s.result){try{s.result=inspectMotionContext(current.shot,compileReferenceFacts(current.ref,view.profileFor),{...current.context,...s.catalog})}catch(e){s.result={supported:false,reason:e.message,hops:[]}}}
   show();return {current,stamp};
  };
  view.compute=compute;view.show=show;
  root.ontoggle=()=>{s.open=root.open;if(root.open)compute(true)};
  select.onchange=()=>{s.hop=Number(select.value);show()};
  refresh.onclick=()=>{s.seq++;s.busy=false;s.catalog=null;compute(true)};
  check.onclick=async()=>{
   const {stamp}=compute();if(!s.result?.supported||!view.fetcher||s.busy)return;
   const id=++s.seq;s.busy=true;check.disabled=true;set(status,'Checking Native file catalogs…');
   try{
    const [files,refmods]=await Promise.all([listing(view.fetcher,''),listing(view.fetcher,'?folder=refmods')]);
    if(id!==s.seq||stamp!==JSON.stringify(snapshot(node))){if(id===s.seq){s.busy=false;compute(true)}return}
    s.catalog={files,refmods};s.busy=false;compute(true);
   }catch(e){if(id===s.seq){s.busy=false;s.catalog=null;compute(true);set(status,'Catalog check failed / '+e.message)}}
  };
 }
 view.profileFor=profileFor;view.fetcher=fetcher;
 // The surrounding workspace already remounts on its existing scan. Do not
 // start any new timers or requests. Only compute while this panel is open.
 if(view.root.open){
  const stamp=JSON.stringify(snapshot(node));
  if(stamp!==s.stamp||!s.result)view.compute();
  else if(view.renderedResult!==s.result||view.renderedBusy!==s.busy)view.show();
 }
}
