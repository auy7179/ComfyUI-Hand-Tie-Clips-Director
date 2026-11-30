/* Director orchestration foundation. Only named, bounded native adapters.
 * No generated code, arbitrary URLs, workflow execution or automatic queue.
 */
export const TOOLS=Object.freeze({
 context:{effect:"read",available:true},
 catalog:{effect:"read",available:true},
 recommend:{effect:"draft",available:true},
 standard_preview:{effect:"draft",available:true,endpoint:"/h3_ref_chain/sandtie/write"},
 standard_stage:{effect:"editor-draft",available:true,approval:true},
 write_plan:{effect:"draft",available:true,endpoint:"/h3_ref_chain/plan"},
 apply_plan:{effect:"native-plan",available:true,approval:true},
 mv_handoff:{effect:"navigation",available:true,approval:true},
 refine_hop:{effect:"draft",available:false},
 queue_render:{effect:"render",available:false},
 review_video:{effect:"read",available:false}
});
const copy=x=>JSON.parse(JSON.stringify(x));
const sort=x=>Array.isArray(x)?x.map(sort):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,sort(x[k])])):x;
export const same=(a,b)=>JSON.stringify(sort(a))===JSON.stringify(sort(b));
const ROUTES=Object.freeze({standard:"STANDARD single-clip preview",write:"WRITE multi-hop / story plan",continuous:"WRITE continuous plan",mv:"MV Studio handoff"});
export const routePrompt=()=> "Choose a workflow only when the user is asking for a production plan. Append at most one exact marker [[ROUTE:standard]], [[ROUTE:write]], [[ROUTE:continuous]], or [[ROUTE:mv]]. STANDARD writes one clip; WRITE plans one or many hops; continuous uses WRITE with a continuity brief; MV requires user handoff to MV Studio. Do not claim to have executed tools. Existing preset recommendations are separate. Ask before changes.";
export function chooseRoute(answer,context){
 const hops=Number(context.hops);
 if(!Number.isInteger(hops)||hops<1||hops>24)throw Error("Hop count must be 1–24");
 const markers=[...String(answer||"").matchAll(/\[\[ROUTE:([^\]\r\n]+)\]\]/g)].map(m=>m[1]);
 const suggested=markers.length===1&&Object.hasOwn(ROUTES,markers[0])?markers[0]:null;
 const text=String(context.brief||"")+" "+String(context.message||"");
 const noMv=/(?:ไม่(?:ต้องการ|ต้อง|เอา|ใช่|ทำ|อยากทำ)(?:เป็น)?\s*(?:MV\b|เอ็มวี|มิวสิควิดีโอ|music[ -]video)|\b(?:no|not(?:\s+a)?|without)\s+(?:MV\b|music[ -]video))/i.test(text);
 let route=suggested||((hops>1)?"write":"standard"), reason=suggested?"AI recommendation":"Conservative fallback; no valid route marker";
 if(context.song){route="mv";reason="Master audio requires MV review";}
 else if(!noMv&&/\b(?:music video|music-video|MV)\b|เอ็มวี|มิวสิควิดีโอ/i.test(text)){route="mv";reason="Music workflow requires MV review";}
 else if(noMv&&route==="mv"){route=hops>1?"write":"standard";reason="Explicit non-MV intent; review normal production route";}
 else if(/\b(?:one[- ]take|long[- ]take|continuous|single uninterrupted take)\b|คลิปยาวต่อเนื่อง|ลองเทค|ช็อตยาวต่อเนื่อง/i.test(text)&&hops>1){route="continuous";reason="Continuous multi-hop brief";}
 else if(hops>1&&route==="standard"){route="write";reason="STANDARD supports a single hop per request";}
 else if(hops===1&&route==="continuous"){route="standard";reason="One-hop continuous clip; use STANDARD single clip";}
 if(route==="standard"&&context.requiresWrite){route="write";reason="Explicit subject mapping or ordered lighting/optics requires WRITE";}
 if(route==="standard"&&context.duration&&context.nativeDuration&&context.duration!==context.nativeDuration){route="write";reason="Approved duration differs from Native; WRITE carries explicit per-hop duration without modifying Native defaults";}
 if(route==="standard"&&context.existingShots>1){route="write";reason="Existing multi-hop plan protected; use WRITE or switch to a single-clip project explicitly";}
 return {route,label:ROUTES[route],reason,suggested,hops,tool:route==="standard"?"standard_preview":route==="mv"?"mv_handoff":"write_plan"};
}
export function ensureRoute(plan,context){
 if(!plan||!Object.hasOwn(ROUTES,plan.route)||plan.hops!==Number(context.hops))throw Error("Route changed; recommend workflow again");
 if(plan.route==="standard"&&(context.hops!==1||context.existingShots>1||context.song))throw Error("Single-clip route incompatible with current project");
 if(context.song&&plan.route!=="mv")throw Error("Master audio requires MV review");
 if(plan.route==="continuous"&&context.hops<2)throw Error("Continuous plan needs multiple hops; choose hop count first");
 return plan;
}
export function validateContinuousPlan(plan){
 const doc=typeof plan==="string"?JSON.parse(plan):plan,shots=Array.isArray(doc)?doc:doc?.shots;
 if(!Array.isArray(shots)||shots.length<2)throw Error("Continuous plan requires multiple hops");
 for(const [i,shot] of shots.entries()){
  if(i>0&&(shot.anchor==="restart"||shot.directives?.join!=="continuous"))throw Error("Hop "+(i+1)+": continuous route requires explicit join=continuous and no restart");
  const text=[shot.beat,shot.prose].filter(Boolean).join("\n");
  const cuts=[...text.matchAll(/\[\s*Shot\s+(\d+)\s*\]/gi)].map(m=>Number(m[1]));
  if(cuts.some(x=>x>1)||/\bhard cut\s+to\b|\bcut\s+to\s+(?:a|an|the)\b/i.test(text))throw Error("Hop "+(i+1)+": internal cut conflicts with continuous route");
 }
 return true;
}
const BOOLS=["time_tied","kinetic_grip","eye_scan","double_knot","wake_writer","link_prev_hop"];
const CONTROL_DEFAULTS={motion:"natural",energy:"steady",expression:"natural",life:"natural",expr_read:"auto",talk_mode:"auto",sound_mode:"auto",pov:"off",fx_timing:"delayed_mid"};
const CONTROLS=Object.freeze({motion:["freeze","slow","natural","brisk","max"],energy:["hush","calm","steady","charged","peak"],expression:["stoic","subtle","natural","vivid","theatrical"],life:["lock","subtle","natural","alive","hyper"],expr_read:["auto","stoic","warm","tense","sly","intense","sensual"],talk_mode:["auto","talk_all","quotes_only","silent"],sound_mode:["auto","pure_bgm","quiet_air","foley"],pov:["off","male","female"],fx_timing:["from_start","delayed_mid"]});
export function prepareFlavors(native,selected,controls,modes){
 if(!native?.flavors||!native?.catalog||!Object.values(native.catalog).some(items=>Array.isArray(items)&&items.length))throw Error("STANDARD catalog not loaded");
 const out={dial_modes:{},output_format:"h3_auto",aspect:String(native.aspect||"16:9")};
 // Inherit Native processing preferences, not another project's creative selections.
 for(const k of BOOLS)out[k]=Boolean(native.flavors[k]);
 Object.assign(out,CONTROL_DEFAULTS);
 for(const k of Object.keys(native.catalog))out[k]="";
 for(const [cat,ids] of Object.entries(selected||{})){
  if(!Object.hasOwn(native.catalog,cat)||!Array.isArray(ids)||!ids.length)throw Error("Unsupported native category: "+cat);
  const entries=native.catalog[cat];
  if(ids.some(id=>typeof id!=="string"||id.includes(",")||!entries.some(p=>p.id===id&&!p.multi_hop_only)))throw Error("Unknown or multi-hop-only preset: "+cat);
  const mode=modes?.[cat]||"sequence";
  if(!["sequence","blend","split"].includes(mode)||mode==="split"&&!["wardrobe","character","combat"].includes(cat))throw Error("Unsupported native mode: "+cat);
  out[cat]=[...new Set(ids)].join(",");out.dial_modes[cat]=mode;
 }
 for(const [k,val] of Object.entries(controls||{})){
  if(!Object.hasOwn(CONTROLS,k)||!CONTROLS[k].includes(val))throw Error("Unsupported native control: "+k);
  out[k]=val;
 }
 // Preview must not write Reference Bank or promote refs via the native scan path.
 out.eye_scan=false;out.link_prev_hop=false;out.steering_bind=false;
 return out;
}
export function buildStandardRequest({native,brief,refPlan,startImage,voices,flavors}){
 if(!String(brief||"").trim())throw Error("Brief is empty");
 if(!String(native.duration||"").trim())throw Error("Native duration unavailable");
 return {stage:"fast",brief:String(brief),plan:"",duration:String(native.duration),ref_plan:String(refPlan||""),start_image_file:String(startImage||""),voice_files:copy(voices||[]),prev_hop_context:"",flavors:copy(flavors),extracted_video:null};
}
export function validateStandardResult(result,request,exact=[]){
 if(!result?.ok||typeof result.block!=="string"||!result.block.trim())throw Error(result?.error||(result?.errors||[]).join("; ")||"Native writer returned no valid prompt");
 if(result.updated_ref_plan){
  const parse=t=>String(t||"").trim()?JSON.parse(t):{};
  if(!same(parse(result.updated_ref_plan),parse(request.ref_plan)))throw Error("Native writer proposes reference changes; review REFS manually before retrying");
 }
 const spoken=[...result.block.matchAll(/<d>([\s\S]*?)<\/d>/gi)].map(m=>m[1].replace(/^\s*\[[^\]]+\]\s*/,"").trim());
 if(request.flavors.talk_mode==="silent"&&spoken.length)throw Error("Silent clip contains spoken dialogue");
 for(const line of exact)if(!spoken.includes(line))throw Error("Missing exact dialogue: "+line);
 if(request.flavors.talk_mode==="quotes_only"&&spoken.some(line=>!exact.includes(line)))throw Error("Unexpected dialogue in Quotes mode");
 return {brief:request.brief,plan:String(result.plan||result.skeleton||""),block:result.block,warnings:Array.isArray(result.warnings)?result.warnings.map(String):[],flavors:copy(request.flavors)};
}
export async function runStandardPreview(request,{fetcher=fetch,signal}={}){
 if(request.stage!=="fast"||request.flavors?.eye_scan!==false||request.flavors?.steering_bind!==false)throw Error("Unsafe preview request");
 const response=await fetcher(TOOLS.standard_preview.endpoint,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(request),signal});
 const data=await response.json();if(!response.ok)throw Error(data.error||"STANDARD request failed");
 return data;
}
