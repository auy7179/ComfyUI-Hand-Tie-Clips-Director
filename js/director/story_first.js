/* Preview 2.5 opt-in story contract. Pure helpers; no Native writes. */
export function storyEnabled(s){return s?.storyFlow?.mode==="story"}

export function makeStoryFlow(saved){const flow=saved?.storyFlow;if(flow&&["story","quick"].includes(flow.mode))return JSON.parse(JSON.stringify(flow));return {mode:saved&&typeof saved==="object"?"quick":"story",candidate:null,approved:null,directionApproval:null}}

export function storyInputStamp(s,base,inventory){const copy=x=>JSON.parse(JSON.stringify(x));const controls=Object.fromEntries(Object.entries(s.fixes||{}).map(([k,v])=>[k,Object.fromEntries(Object.entries(v||{}).filter(([f])=>["talk_mode","pov","link_prev_hop"].includes(f)))]).filter(([,v])=>Object.keys(v).length));return copy({brief:s.brief||"",dialogue:s.dialogue||"",hops:Number(s.hops),production:s.production||"",language:s.language||"",modelInstructions:s.modelInstructions||"",productionTiming:s.productionTiming||null,timingPending:s.timingPending||null,controls,base,inventory})}

export function validateStory(story,hops,inventory=[]){const fields=["title","synopsis","continuity"],beatFields=["location","time","start","action","acting","end","light_source","sound"];const str=(x,k)=>{if(typeof x!=="string"||!x.trim()||x.length>4000)throw Error("Story: missing/invalid "+k);return x.trim()};if(!story||typeof story!=="object"||Array.isArray(story))throw Error("Story: missing structured story");if(!Number.isInteger(hops)||hops<1||hops>24)throw Error("Story: invalid Hop count");const out=Object.fromEntries(fields.map(k=>[k,str(story[k],k)]));if(!Array.isArray(story.beats)||story.beats.length!==hops)throw Error("Story: expected "+hops+" ordered beats");out.beats=story.beats.map((b,i)=>{if(!b||b.hop!==i+1)throw Error("Story: invalid ordered Hop "+(i+1));return {hop:i+1,...Object.fromEntries(beatFields.map(k=>[k,str(b[k],"Hop "+(i+1)+" / "+k)]))}});const tags=new Set(inventory.map(r=>String(r.tag||"").replace(/^@/,"")));for(const match of JSON.stringify(out).matchAll(/@([A-Za-z0-9_][A-Za-z0-9_-]*)/g))if(!tags.has(match[1]))throw Error("Story: unknown REFS tag @"+match[1]);return out}

export function storyText(story){return JSON.stringify(story,null,2)}

export function approvedStory(flow,stamp,same){if(!flow?.approved||flow.candidate||!same(flow.approved.stamp,stamp))throw Error("Approve the current Story & Beats before direction / อนุมัติเรื่องและบีตก่อน");return flow.approved}

export function storyIntent(flow){return flow?.mode==="story"?{story:flow.approved?.story||null,stamp:flow.approved?.stamp||null,source:flow.approved?.source||"",revision:flow.approved?.revision||0}:undefined}

export function approveStory(flow,stamp,hops,inventory,same){if(!flow?.candidate||!same(flow.candidate.stamp,stamp))throw Error("Story inputs changed; develop again / บรีฟหรือ REFS เปลี่ยนแล้ว");const story=validateStory(flow.candidate.story,hops,inventory);return {...flow,candidate:null,approved:{story,stamp:JSON.parse(JSON.stringify(stamp)),source:String(flow.candidate.source||""),revision:(flow.approved?.revision||0)+1},directionApproval:null}}

export function requireDirection(flow,stamp,same){if(!flow?.directionApproval||!same(flow.directionApproval,stamp))throw Error("Review and approve current Direction before writing / อนุมัติการกำกับก่อนเขียน")}
