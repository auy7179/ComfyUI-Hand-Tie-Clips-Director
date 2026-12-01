import {readFile} from 'node:fs/promises';
const m=await import('data:text/javascript;base64,'+Buffer.from(await readFile(new URL('../js/director/preset_preview.js',import.meta.url))).toString('base64'));
let n=0;const check=(b,l)=>{if(!b)throw Error(l);n++};const reject=(f,l)=>{let ok=false;try{f()}catch{ok=true}check(ok,l)};
const e={key:'camera:x',category:'camera',label:'Orbit',rule:'Move around the subject.'},name='a'.repeat(64)+'.mp4';
const old={images:true,previews:{[e.key]:'director_previews/a.png'}};
check(m.previewKind(old,e).image&&!m.clipFor(old,e),'legacy image compatibility');
check(m.clipFor({...old,clips:{[e.key]:name}},e)===name,'clip registry');
check(!m.clipFor({...old,clips:{[e.key]:'../x.mp4'}},e),'bad file key');
check(!m.clipFor({...old,images:false,clips:{[e.key]:name}},e),'preview off');
check(m.clipExtension({name:'a.MP4',size:16})==='mp4','MP4');
check(m.clipExtension({name:'a.webm',size:16})==='webm','WebM');
reject(()=>m.clipExtension({name:'a.mp4',size:m.MAX_PREVIEW_CLIP+1}),'limit');
reject(()=>m.clipExtension({name:'a.html',size:3}),'extension');
const rule=m.ruleForBrief(e);check(rule==='[camera: Orbit] Move around the subject.','English rule');
reject(()=>m.ruleForBrief({...e,category:'combo'}),'no combo flatten');
const before='@jay เดินอยู่';const after=m.appendBrief(before,rule);
check(after===before+'\n'+rule,'append preserve');
check(m.appendBrief(after,rule)===after,'duplicate prevention');
check(m.appendBrief(before,rule,true)===before+' '+rule,'single line input');
check(m.appendBrief(before+' '+rule,rule,true)===before+' '+rule,'single line duplicate');
for(const tab of ['studio','swap','write']){const a=m.sharedPreviewMode(tab);check(a.visible&&a.brief&&!a.nativeControls,tab+' native isolation')}
for(const tab of ['standard','director_assist']){const a=m.sharedPreviewMode(tab);check(a.visible&&a.nativeControls&&!a.brief,tab+' native picker')}
check(m.sharedPreviewMode('refs').visible&&!m.sharedPreviewMode('refs').brief,'refs preview');
check(!m.sharedPreviewMode('run').visible,'run unchanged');
console.log('PASS '+n+' preview assertions');
