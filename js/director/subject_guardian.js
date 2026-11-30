/* Director drafts contain acting beats, not user-authored full H3 prompts.
 * Native is the sole owner of final media/subject ordinals. */
export const SUBJECT_WRITER_RULE='Write acting beats only, using registered @tags. Never emit subject_definitions:, retention_analysis:, integrated_multimodal_description: or literal <Subject N>, <Picture N>, <Video N>, <Audio N> outside spoken dialogue. Native builds definitions and media bindings. Preserve spoken Thai exactly.';
export function subjectGuardScope(context={}){
 return context.pin_mech==='motion_context'&&context.hop_script==='next'&&!String(context.master_audio_file||'').trim()&&!context.swap&&context.hasRefs!==false;
}
export function checkSubjectDraft(shotPlan,context={}){
 if(!subjectGuardScope(context))return;
 const p=typeof shotPlan==='string'?JSON.parse(shotPlan):shotPlan,shots=Array.isArray(p)?p:p?.shots;
 if(!Array.isArray(shots))throw Error('Invalid Native shot plan');
 for(const [i,s] of shots.entries()){
  for(const k of ['beat','prose']){
   const body=String(s?.[k]??'').replace(/<d(?:\s[^>]*)?>[\s\S]*?<\/d>/gi,'');
   if(/(?:subject_definitions|retention_analysis|integrated_multimodal_description)\s*:/i.test(body))throw Error('Hop '+(i+1)+': '+k+' contains full H3 fields. Write acting beats; Native owns definitions.');
   if(/<(?:Subject|Picture|Video|Audio)\s+\d+>/i.test(body))throw Error('Hop '+(i+1)+': '+k+' contains fixed media/Subject ordinals. Use registered @tags.');
  }
 }
}
