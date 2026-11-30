import {readFile} from 'node:fs/promises';
const m=await import('data:text/javascript;base64,'+Buffer.from(await readFile(new URL('../js/director/reference_compiler.js',import.meta.url))).toString('base64'));
let n=0;const check=(b,l)=>{if(!b)throw Error(l);n++};
const plan={subjects:{1:{name:'JAY',locked:'ผมดำ',context:'white shirt'}},refs:[
 {tag:'jay_face',file:'jay_face',source:'refmod',subject:1,retention:'fully_preserved',voice:'jay.wav'},
 {tag:'jay_body',file:'body.png',subject:1,retention:'fully_preserved'},
 {tag:'coat',file:'coat.png',subject:1,retention:'partially_copy',shots:[1,2]},
 {tag:'room',file:'room.png',shots:[1]},
 {tag:'boots',file:'boots.png',shots:[3]},
 {tag:'audio',voice:'voice.wav',subject:1,shots:[2]},
]};
const roles={jay_face:'identity',jay_body:'identity',coat:'wardrobe',room:'location',boots:'product'};
const profile=r=>({type:roles[r.tag],profileKnown:!!roles[r.tag]});
const old=JSON.stringify(plan),facts=m.compileReferenceFacts(plan,profile);
check(JSON.stringify(plan)===old,'read only');
check(facts.subjects.length===1&&facts.subjects[0].identityTags.length===2,'group plates by subject');
check(facts.assets[2].type==='wardrobe','wardrobe role');
check(facts.assets[3].type==='background','location alias');
check(facts.subjects[0].locked==='ผมดำ','Thai locked text exact');
check(m.referenceWriterContext(facts).includes('white shirt'),'context retained');
check(m.referenceWriterContext(facts).includes('Native resolves them'),'no invented ordinals');
check(m.primaryCast(plan.refs,profile).map(r=>r.tag).join()==='jay_face','one representative');
check(m.compileReferenceFacts([{tag:'coat',file:'coat.png',subject:1,retention:'partially_copy'}]).subjects.length===0,'wardrobe not cast');
check(m.resolveRole({subject:1,retention:'fully_preserved'},{type:'auto',profileKnown:true})==='auto','explicit unknown');
check(m.resolveRole({subject:1,retention:'fully_preserved'})==='identity','native identity fallback');
check(m.resolveRole({subject:1,retention:'prop'})==='prop','prop not cast');
check(m.resolveRole({subject:1,retention:'fully_preserved'},{type:'product'})==='product','explicit product');
check(m.compileReferenceFacts([{tag:'legacy',slot:1}]).assets[0].legacySlot,'legacy');
const ctx={pin_mech:'motion_context',hop_script:'next',voice_every_hop:'off',globalVoices:[]};
const shots={shots:[{}, {}, {anchor:'restart',refs:['boots']}]};
const result=m.inspectMotionContext(shots,facts,ctx);
check(result.supported&&result.certainty==='configured-preview','configured only');
check(result.hops[0].visualTags.join()==='jay_face,jay_body,coat,room','rail order');
check(result.hops[1].visualTags.join()==='coat','unscheduled off');
check(result.hops[1].voiceTags.join()==='audio','audio-only schedule');
check(result.hops[1].voiceGate==='off','continuation off');
check(result.hops[2].visualTags.join()==='boots','product only');
check(result.hops[2].voiceGate==='eligible'&&!result.hops[2].voiceTags.length,'no identity voice added');
const run=(s,c={})=>m.inspectMotionContext({shots:[{},s]},facts,{...ctx,...c}).hops[1];
check(run({refs:['room','jay_face','room']}).visualTags.join()==='room,jay_face','explicit order overrides schedule');
check(run({refs:[]}).visualTags.length===0,'empty override');
check(run({refs:'none'}).visualTags.length===0,'none override');
check(run({refs:['fake']}).unknownTags[0]==='fake','unknown visible');
check(run({anchor:'restart'}).mode==='restart-scheduled','restart auto selection');
check(run({},{voice_every_hop:'speaking'}).voiceGate==='depends-on-compiled-speech','speech uncertain');
check(run({},{voice_every_hop:'on'}).voiceGate==='eligible','voice on');
check(run({},{hop_script:'repeat'}).visualTags.includes('jay_face'),'non-next rides');
check(!m.inspectMotionContext(shots,facts,{...ctx,pin_mech:'hand_tie'}).supported,'hand tie isolated');
check(!m.inspectMotionContext(shots,facts,{...ctx,master_audio_file:'song.wav'}).supported,'MV isolated');
check(!m.inspectMotionContext(shots,facts,{...ctx,swap:true}).supported,'swap isolated');
check(!m.inspectMotionContext('',facts,ctx).supported,'no shot plan');
const catalog={files:[{name:'body.png',kind:'image'},{name:'coat.png',kind:'image'},{name:'boots.png',kind:'image'},{name:'jay.wav',kind:'audio'}],refmods:[{name:'jay_face',has_audio_latent:true}]};
const disk=m.inspectMotionContext(shots,facts,{...ctx,...catalog});
check(disk.certainty==='catalog-preview','catalog preview');
check(disk.diagnostics.some(x=>x.tag==='room'&&x.kind==='visual'),'missing media');
check(!disk.hops[0].visualTags.includes('room'),'not listed');
check(disk.hops[0].expandedMediaUnknown,'refmod expansion not claimed');
check(disk.hops[0].videoAudioUnknown,'video audio unknown');
check(m.inspectMotionContext({shots:[{}, {anchor:'restart'}]},m.compileReferenceFacts([{tag:'x',file:'x.png',shots:[1]}]),ctx).hops[1].mode==='restart-fallback','fallback diagnostic');
check(!m.inspectMotionContext(shots,m.compileReferenceFacts([{tag:'x',file:'x.png',shots:[]}]),ctx).supported,'invalid row schedule not normalized');
check(JSON.stringify(plan)===old,'inspector read only');
const extra=m.compileReferenceFacts({refs:[{tag:'coat',file:'coat.png',subject:2,retention:'partially_copy'}],subjects:{2:{name:'NONT',locked:'คงเดิม',context:'new clothes'}}});
check(extra.subjects.length===0&&extra.subjectMetadata.length===1,'metadata without identity retained');
check(m.referenceWriterContext(extra).includes('คงเดิม'),'unconfirmed subject text retained');
check(!m.compileReferenceFacts([{tag:'audio',voice:'voice.wav',slot:1,legacy_slot:null}]).assets[0].legacySlot,'normalized audio-only slot not legacy');
check(m.compileReferenceFacts([{tag:'legacy',slot:1}]).assets[0].legacySlot,'raw legacy row detected');
check(!m.inspectMotionContext(shots,facts,{...ctx,hop_script:''}).supported,'missing native hop mode');
const audioFacts=m.compileReferenceFacts([{tag:'timbre',file:'vmod',source:'refmod'}]);
const audioOnly=m.inspectMotionContext({shots:[{}]},audioFacts,{...ctx,files:[],refmods:[{name:'vmod',kind:'audio',has_audio_latent:true}]});
check(!audioOnly.hops[0].visualTags.length&&audioOnly.hops[0].voiceTags[0]==='timbre','audio RefMod not visual');
check(!audioOnly.diagnostics.length,'audio RefMod not missing');
const stamp=m.referenceProfileStamp(plan.refs,profile);
check(JSON.stringify(stamp)===JSON.stringify(m.referenceProfileStamp(plan.refs,r=>({...profile(r),unrelated:'ignore'}))),'unrelated UI metadata not stamped');
check(JSON.stringify(stamp)!==JSON.stringify(m.referenceProfileStamp(plan.refs,r=>({...profile(r),language:'Thai'}))),'language change invalidates draft');
check(JSON.stringify(stamp)!==JSON.stringify(m.referenceProfileStamp(plan.refs.map(r=>r.tag==='jay_body'?{...r,inherited_voice:'new.wav'}:r),profile)),'inherited voice change invalidates draft');
console.log('PASS '+n+' reference compiler assertions');
