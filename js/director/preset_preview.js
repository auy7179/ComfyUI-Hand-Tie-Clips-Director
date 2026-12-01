/* Preview-only metadata; never included in Native rules or ref_plan. */
export const MAX_PREVIEW_CLIP=8*1024*1024;
export function clipFor(state,entry){
 const name=state.images&&entry&&state.clips?.[entry.key];
 return typeof name==='string'&&/^[0-9a-f]{64}\.(mp4|webm)$/.test(name)?name:null;
}
export function previewKind(state,entry){
 return {image:!!(state.images&&entry&&state.previews?.[entry.key]),clip:!!clipFor(state,entry)};
}
export function clipExtension(file){
 const ext=String(file?.name||'').toLowerCase().split('.').pop();
 if(!['mp4','webm'].includes(ext))throw Error('เลือก MP4 / WebM เท่านั้น');
 if(!Number.isFinite(file.size)||file.size<=0||file.size>MAX_PREVIEW_CLIP)throw Error('คลิปต้องมีขนาดไม่เกิน 8 MiB');
 return ext;
}
export function ruleForBrief(entry){
 const rule=String(entry?.rule||'').trim();
 if(!rule||entry.category==='combo')throw Error('Preset นี้ไม่มี Rule เดี่ยวสำหรับ Brief; ใช้ native picker หรือคัดลอกคำอธิบาย');
 return '['+String(entry.category)+': '+String(entry.label)+'] '+rule;
}
export function appendBrief(before,rule,singleLine=false){
 const text=String(before||'').trimEnd(),r=String(rule||'').trim().replace(singleLine?/\s+/g:/$^/g,' ');
 if(!r)throw Error('Empty preset rule');
 if(text.split('\n').some(line=>line===r)||text===r||singleLine&&text.includes(r))return text;
 return text?(text+(singleLine?' ':'\n')+r):r;
}

export function sharedPreviewMode(tab){const nativeControls=tab==='standard'||tab==='director_assist';const brief=['studio','swap','write'].includes(tab);return {visible:nativeControls||brief||tab==='refs',nativeControls,brief,label:({studio:'STUDIO / MV',swap:'SWAP',write:'WRITE',standard:'STANDARD',director_assist:'AI ASSIST',refs:'REFS'})[tab]||''}}
