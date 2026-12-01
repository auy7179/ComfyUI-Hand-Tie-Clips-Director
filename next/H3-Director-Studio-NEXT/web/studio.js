import { app } from '../../scripts/app.js';
import { api } from '../../scripts/api.js';

const MODES = {film:'FILM / CLIP', mv:'MUSIC VIDEO', swap:'SWAP'};
const ENDPOINT = '/director_next/v1/studio';
const CLASS = 'DirectorNextStudio';
let active = null;
function el(tag, text='', cls='') {
    const n = document.createElement(tag); n.textContent = text; n.className = cls; return n;
}
function button(text, fn, cls='') {
    const n = el('button', text, cls); n.type='button'; if(fn) n.onclick=fn; else n.disabled=true; return n;
}
function field(label, control) {
    const n=el('label', '', 'dn-field'); n.append(el('span',label),control); return n;
}
async function rpc(action, extra={}) {
    const r=await api.fetchApi(ENDPOINT,{method:'POST',headers:{'Content-Type':'application/json','X-Director-Next':'1'},body:JSON.stringify({action,...extra})});
    const j=await r.json(); if(!r.ok || !('result' in j)) throw Error(j.error || `HTTP ${r.status}`); return j.result;
}
function clone(x){return JSON.parse(JSON.stringify(x));}
function newId(prefix){return `${prefix}-${Date.now().toString(36)}-${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`;}
function input(value='', placeholder='') {const n=el('input');n.value=value;n.placeholder=placeholder;return n;}
function area(value='', placeholder='') {const n=el('textarea');n.value=value;n.placeholder=placeholder;return n;}
function loadCss(){if(document.getElementById('dn-next-css'))return;const n=el('link');n.id='dn-next-css';n.rel='stylesheet';n.href=new URL('./studio.css',import.meta.url).href;document.head.append(n);}

// P3: browse existing saved Bible; selections are NEXT draft metadata only.
const ROLE_LABEL={identity:'ตัวละคร',wardrobe:'ชุด',background:'สถานที่',prop:'พร็อพ',product:'สินค้า',pose_motion:'ท่าทาง',bodyshape:'รูปร่าง',style:'สไตล์',helper:'ตัวช่วย',generic:'ทั่วไป',unknown:'ยังไม่จัดประเภท'};
function thumb(a,member=null){
    const img=el('img','','dn-thumb');img.alt=a.label||a.file;img.loading='lazy';
    const query=member===null?new URLSearchParams({file:a.file,source:a.source,w:'192'}):new URLSearchParams({name:a.file,member:String(member),w:'192'});
    img.src=api.apiURL((member===null?'/h3_ref_chain/sandtie/thumb?':'/h3_ref_chain/refmod_thumb?')+query);
    img.onerror=()=>{img.hidden=true;};return img;
}
function openLibrary(p,onUse){
    const d=el('dialog','','dn-library'),head=el('header','','dn-header'),tools=el('div','','dn-toolbar'),status=el('p','กำลังอ่านคลังเดิม…','dn-muted'),body=el('div','','dn-lib-body'),grid=el('div','','dn-lib-grid'),detail=el('section','','dn-panel');
    const search=input('','ค้นหา ชื่อ / @tag / ไฟล์'),category=el('select');
    for(const [k,label] of [['all','ทุกประเภท'],...Object.entries(ROLE_LABEL)]){const o=el('option',label);o.value=k;category.append(o);}
    let rows=[],selected=null,serial=0,page=0;
    const prev=button('‹',()=>{page--;draw();}),next=button('›',()=>{page++;draw();}),count=el('small','','dn-muted');
    head.append(el('strong','Shared Asset Library · Read only'),button('×',()=>d.close(),'dn-close'));tools.append(search,category,prev,count,next,button('Refresh',load));body.append(grid,detail);d.append(head,tools,status,body);document.body.append(d);d.addEventListener('close',()=>{serial++;d.remove();});d.showModal();
    search.oninput=category.onchange=()=>{page=0;draw();};
    async function load(){const seq=++serial;selected=null;rows=[];draw();status.textContent='กำลังอ่านคลังเดิม…';try{const r=await rpc('library');if(seq!==serial||!d.isConnected||!d.open)return;rows=r.assets;page=0;status.textContent=rows.length+' รายการจาก Reference Bible ที่บันทึกไว้ · '+(r.warnings.join(' · ')||'ไม่แก้ไขคลังต้นฉบับ');draw();}catch(e){if(seq===serial&&d.isConnected&&d.open)status.textContent=String(e.message||e);}}
    function draw(){const q=search.value.toLowerCase().trim().split(/\s+/).filter(Boolean),filtered=rows.filter(a=>(category.value==='all'||a.role===category.value)&&q.every(w=>[a.label,a.tag,a.file,a.description,a.role,ROLE_LABEL[a.role]].join(' ').toLowerCase().includes(w)));page=Math.max(0,Math.min(page,Math.ceil(filtered.length/30)-1));grid.replaceChildren();count.textContent=(page+1)+' / '+Math.max(1,Math.ceil(filtered.length/30));prev.disabled=page===0;next.disabled=(page+1)*30>=filtered.length;
        for(const a of filtered.slice(page*30,page*30+30)){const b=button('',()=>pick(a),'dn-lib-card');b.append(thumb(a),el('strong',a.label),el('small',ROLE_LABEL[a.role]+' · '+a.source,'dn-muted'));if(p.refs.some(r=>r.asset_id===a.asset_id))b.append(el('small','Active','dn-ok'));grid.append(b);}
        if(!filtered.length)grid.append(el('p','ไม่พบรายการที่ตรงกัน (หากคลังยังไม่มีข้อมูล ให้เปิด Reference Bible เดิมเพื่อตรวจสอบ)','dn-muted'));if(!selected)detail.replaceChildren(el('p','เลือก Asset เพื่อดูรายละเอียด','dn-muted'));
    }
    function pick(a){selected=a;const seq=++serial;detail.replaceChildren(thumb(a),el('h3',a.label),el('p','@'+a.tag+' · '+ROLE_LABEL[a.role]+' · '+a.file),el('p',a.description||'ไม่มีคำอธิบาย','dn-muted'),el('p',a.profile_notes,'dn-muted'),el('p','Voice metadata: '+(a.voice_hint||'ไม่ระบุ')+' · '+(a.voice_policy||'unknown')+' (ยังไม่ผูกเสียง)','dn-muted'));
        let selectedMembers=a.members===null?null:[...a.members],checked=false;
        const owner=el('select'),none=el('option','ไม่กำหนด');none.value='';owner.append(none);for(const r of p.refs.filter(r=>r.asset?.role==='identity')){const o=el('option',r.label||r.asset_id);o.value=r.id;owner.append(o);}
        const needsOwner=['wardrobe','pose_motion','bodyshape'].includes(a.role);if(needsOwner)detail.append(field('Assigned to · เลือกตัวละคร',owner));
        const members=el('div','','dn-members'),use=button('Use in this Production',()=>{if(a.ambiguous||p.refs.some(r=>r.asset_id===a.asset_id))return;if(needsOwner&&!owner.value){status.textContent='เลือกตัวละครที่เป็นเจ้าของ Asset ก่อน';return;}if(checked&&selectedMembers!==null&&!selectedMembers.length){status.textContent='ต้องเลือกอย่างน้อยหนึ่ง Member';return;}onUse(a,owner.value,selectedMembers,checked);d.close();},'dn-primary');
        use.disabled=a.ambiguous||p.refs.some(r=>r.asset_id===a.asset_id)||a.role==='unknown';if(a.ambiguous||a.role==='unknown')detail.append(el('p','ตรวจประเภทหรือรายการซ้ำในคลังเดิมก่อนใช้','dn-error'));
        if(a.source==='refmod'){
            const inspect=button('Inspect RefMod members',async()=>{inspect.disabled=true;try{const r=await api.fetchApi('/h3_ref_chain/refmod_inspect?name='+encodeURIComponent(a.file));const j=await r.json();if(seq!==serial||!d.isConnected||!d.open)return;if(!r.ok||!j.ok||!Array.isArray(j.members))throw Error(j.error||'RefMod unavailable');const all=j.members.filter(m=>Number.isInteger(m.index)&&m.index>=0);checked=true;selectedMembers=selectedMembers===null?all.map(m=>m.index):selectedMembers.filter(i=>all.some(m=>m.index===i));members.replaceChildren(el('p','เลือก Member สำหรับ Production นี้เท่านั้น · '+all.length+' members','dn-muted'),el('p','Inherited voice: '+(j.voice?.file||'ไม่ระบุ')+' (metadata only)','dn-muted'));for(const m of all){const c=el('input');c.type='checkbox';c.checked=selectedMembers.includes(m.index);c.onchange=()=>{selectedMembers=c.checked?[...selectedMembers,m.index].sort((x,y)=>x-y):selectedMembers.filter(i=>i!==m.index);};const label=el('label','','dn-member');label.append(c,thumb(a,m.index),el('span',m.index+' · '+m.name+' · '+m.kind));members.append(label);}}catch(e){if(seq===serial&&d.isConnected&&d.open){members.replaceChildren(el('p',String(e.message||e),'dn-error'));inspect.disabled=false;}}});detail.append(inspect,members);
        }
        detail.append(use);
    }
    load();
}

export function openStudio(){
    if(active?.isConnected){active.focus();return;}
    loadCss();const dialog=el('dialog','','dn-shell');active=dialog;
    const state={mode:'film',p:null,rows:[],selected:{},version:'...',dirty:false,busy:false,probe:null,warnings:[]};
    const header=el('header','','dn-header'), tabs=el('nav','','dn-tabs'), toolbar=el('div','','dn-toolbar');
    const layout=el('div','','dn-layout'), left=el('section','','dn-panel'), center=el('section','','dn-panel'), right=el('section','','dn-panel');
    const status=el('div','กำลังเปิด NEXT…','dn-status'), footer=el('footer','','dn-footer');
    const title=el('div','','dn-brand');title.append(el('strong','H3 Director Studio'),el('span','NEXT','dn-next'),el('small','Development preview','dn-muted'));
    const version=el('small','','dn-muted');header.append(title,version,button('Maximize',e=>{const big=dialog.classList.toggle('dn-max');e.currentTarget.textContent=big?'Restore size':'Maximize';}),button('×',()=>close(),'dn-close'));
    layout.append(left,center,right);dialog.append(header,tabs,toolbar,status,layout,footer);document.body.append(dialog);
    function say(message,err=false){status.textContent=message;status.classList.toggle('dn-error',err);}
    function close(){if(state.busy){say('กำลังบันทึก/โหลด กรุณารอให้เสร็จก่อน',true);return;}if(state.dirty&&!confirm('ทิ้งการแก้ไขที่ยังไม่ได้ Save หรือไม่?'))return;dialog.close();}
    dialog.addEventListener('cancel',e=>{e.preventDefault();close();});
    function unload(e){if(state.dirty){e.preventDefault();e.returnValue='';}}
    window.addEventListener('beforeunload',unload);
    dialog.addEventListener('close',()=>{window.removeEventListener('beforeunload',unload);dialog.remove();if(active===dialog)active=null;});
    function dirty(){state.dirty=true;footer.querySelector('.dn-dirty').textContent='● ยังไม่ได้ Save';footer.querySelector('.dn-restore').disabled=true;}
    function discardOK(){return !state.dirty||confirm('เปลี่ยน Production โดยทิ้งการแก้ไขที่ยังไม่ได้ Save?');}
    async function work(fn, redraw=true){if(state.busy)return;state.busy=true;dialog.setAttribute('aria-busy','true');dialog.classList.add('dn-busy');for(const n of [layout,toolbar,tabs,footer])n.inert=true;try{await fn();}catch(e){say(String(e.message||e),true);}finally{state.busy=false;dialog.removeAttribute('aria-busy');dialog.classList.remove('dn-busy');for(const n of [layout,toolbar,tabs,footer])n.inert=false;if(redraw)paint();}}
    async function list(){const r=await rpc('list');state.rows=r.productions;state.version=r.version.version;state.warnings=r.warnings;}
    async function open(id){const p=await rpc('read',{id});if(p.mode!==state.mode)throw Error('Production mode mismatch');state.p=p;state.selected[p.mode]=p.id;state.dirty=false;}
    async function switchMode(mode){if(mode===state.mode||!discardOK())return;await work(async()=>{await list();const row=state.rows.find(r=>r.mode===mode&&r.id===state.selected[mode])||state.rows.find(r=>r.mode===mode);const p=row?await rpc('read',{id:row.id}):null;if(p&&p.mode!==mode)throw Error('Production mode mismatch');state.mode=mode;state.p=p;state.dirty=false;if(p)state.selected[mode]=p.id;say('Workspace: '+MODES[mode]);});}
    async function create(){if(!discardOK())return;await work(async()=>{const p=await rpc('create',{id:newId(state.mode),mode:state.mode});state.p=p;state.selected[state.mode]=p.id;state.dirty=false;await list();say('สร้าง Production แล้ว');});}
    async function save(){if(!state.p||!state.dirty)return;await work(async()=>{const p=clone(state.p);state.p=await rpc('save',{production:p,expected_revision:p.revision});state.dirty=false;await list();say('บันทึกแล้ว · revision '+state.p.revision);});}
    async function restore(){if(!state.p||state.dirty||!confirm('คืนค่าจาก Last-good ของ Production นี้?'))return;await work(async()=>{state.p=await rpc('restore',{id:state.p.id,expected_revision:state.p.revision});await list();say('คืนค่าแล้ว · revision '+state.p.revision);});}
    async function probeNative(){await work(async()=>{state.probe=null;let found=null;for(const node of ['HandTieClips','H3RefChain']){const r=await api.fetchApi('/object_info/'+node);if(!r.ok)continue;const info=await r.json();if(info[node]){found=await rpc('probe',{object_info:{[node]:info[node]},node});break;}}state.probe=found||{schema_status:'missing',queue_allowed:false};say('ตรวจ Native schema แล้ว (ยังไม่ทดสอบ Render)');});}
    function paint(){
        version.textContent=state.version;tabs.replaceChildren();toolbar.replaceChildren();left.replaceChildren();center.replaceChildren();right.replaceChildren();footer.replaceChildren();
        for(const [mode,name] of Object.entries(MODES)){const b=button(name,()=>switchMode(mode),mode===state.mode?'dn-active':'');b.setAttribute('aria-pressed',String(mode===state.mode));tabs.append(b);}
        const picker=el('select');picker.setAttribute('aria-label','Production');const empty=el('option','เลือก Production');empty.value='';picker.append(empty);
        for(const row of state.rows.filter(r=>r.mode===state.mode)){const o=el('option',row.title+' · r'+row.revision);o.value=row.id;picker.append(o);}
        picker.value=state.p?.id||'';picker.onchange=()=>{const id=picker.value;if(!id||!discardOK()){picker.value=state.p?.id||'';return;}work(async()=>{await open(id);say('เปิด Production แล้ว');});};
        toolbar.append(el('span',MODES[state.mode],'dn-mode'),picker,button('+ New Production',create,'dn-primary'),button('Refresh',()=>{if(discardOK())work(async()=>{await list();if(state.p)await open(state.p.id);say('โหลดรายการใหม่แล้ว');});}));
        if(state.warnings.length)toolbar.append(el('small',state.warnings.join(' · '),'dn-error'));
        left.append(el('h3','Active REFS'),el('p','เลือกจากคลังเดิม · เก็บใน Production นี้เท่านั้น ยังไม่ส่งเข้า Native','dn-muted'));
        center.append(el('h3','Creative Workspace'));
        const p=state.p;
        if(!p){center.append(el('p','สร้าง Production ใหม่ หรือเลือกงานที่มีอยู่ เพื่อเริ่มทดลอง Workspace','dn-empty'));}
        else {
            left.append(button('+ Asset Library',()=>openLibrary(p,(a,owner,members,checked)=>{if(state.p!==p||p.refs.some(r=>r.asset_id===a.asset_id))return;p.refs.push({id:newId('ref'),asset_id:a.asset_id,label:a.label,asset:clone(a),owner_ref:owner||null,members,member_header_checked:checked});state.dirty=true;paint();say('เพิ่ม Asset ใน Draft แล้ว · กด Save');}),'dn-primary'));
            for(const r of p.refs){const card=el('div','','dn-ref');if(r.asset)card.append(thumb(r.asset));card.append(el('strong',typeof r.label==='string'&&r.label?r.label:r.asset_id),el('small',r.asset?(ROLE_LABEL[r.asset.role]||r.asset.role)+' · '+r.asset.source+(r.members?' · '+r.members.length+' members':''):'Test ID · '+r.asset_id,'dn-muted'));if(r.owner_ref)card.append(el('small','Assigned to: '+(p.refs.find(x=>x.id===r.owner_ref)?.label||'Missing owner'),'dn-muted'));card.append(button('×',()=>{if(p.refs.some(x=>x.owner_ref===r.id)){say('ถอด Asset ที่ผูกกับตัวละครนี้ก่อน',true);return;}p.refs=p.refs.filter(x=>x.id!==r.id);state.dirty=true;paint();},'dn-remove'));left.append(card);}
            const refId=input('','asset-id (a-z, 0-9, _ , -)'),label=input('','ชื่อสำหรับแสดงผล');
            const testFields=el('details');testFields.append(el('summary','Advanced · Test ID'),field('Asset ID',refId),field('Label',label),button('+ Add test REF',()=>{const id=refId.value.trim();if(!/^[a-z][a-z0-9_-]{0,63}$/.test(id)||/^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/.test(id)){say('Asset ID ไม่ถูกต้อง (ใช้ตัวเล็กและตัวเลข)',true);return;}p.refs.push({id:newId('ref'),asset_id:id,label:label.value.trim()});state.dirty=true;paint();}));left.append(testFields);
            const name=input(typeof p.settings.title==='string'?p.settings.title:'','ตั้งชื่อ Production');name.oninput=()=>{p.settings.title=name.value;dirty();};
            const brief=area(p.brief,'พิมพ์บรีฟภาษาไทย เช่น เจย์กับนนท์เจอกันครั้งแรกในบาร์ 20 วิ');brief.className='dn-brief';brief.oninput=()=>{p.brief=brief.value;dirty();};
            center.append(field('ชื่อ Production',name),field('Production Brief',brief));
            const chat=el('div','','dn-chat');for(const msg of p.chat){chat.append(el('p',typeof msg?.text==='string'?msg.text:JSON.stringify(msg)));}if(!p.chat.length)chat.append(el('p','ยังไม่มี Notes','dn-muted'));
            const note=area('','บันทึกแนวคิด / ข้อกำกับ (ยังไม่เรียก AI)');
            const send=button('Add note',()=>{if(!note.value.trim())return;p.chat.push({role:'user',text:note.value.trim()});state.dirty=true;paint();});
            note.oninput=()=>{send.disabled=!note.value.trim();};send.disabled=true;
            center.append(el('h4','Creative notes · local only'),chat,note,send);
            const script=area(typeof p.draft.script==='string'?p.draft.script:'','พื้นที่เก็บ Script ที่พิมพ์เอง');script.oninput=()=>{p.draft.script=script.value;dirty();};const scriptBox=el('details');script.setAttribute('aria-label','Manual Script Draft');scriptBox.append(el('summary','Manual Script Draft'),script);center.append(scriptBox);
        }
        right.append(el('h3','Production Inspector'),el('p','Phase 1 P3A · Asset Workspace','dn-muted'));
        for(const x of ['Story & Acting Beats','CAM Build','Presets & Direction','Adaptive Timeline','Reference & Voice Plan','Guardian']){const row=el('div','','dn-inspect');row.append(el('span',x),el('small','Planned','dn-muted'));right.append(row);}
        right.append(el('h3','Native Bridge'),button('Check Native',probeNative,'dn-primary'));
        if(state.probe){const q=state.probe;right.append(el('p',q.node||'Native node not found'),el('p','Schema: '+q.schema_status,q.schema_status==='compatible_shape'?'dn-ok':'dn-error'),el('p','Runtime: unknown · Queue: blocked','dn-muted'));if(q.missing?.length)right.append(el('small','Missing: '+q.missing.join(', ')));if(q.fingerprint)right.append(el('small',q.fingerprint.slice(0,16)+'…','dn-muted'));}else right.append(el('p','ยังไม่ได้ตรวจ schema','dn-muted'));
        const mark=el('span',state.dirty?'● ยังไม่ได้ Save':p?'บันทึกแล้ว · r'+p.revision:'ยังไม่มี Production','dn-dirty');footer.append(mark);
        const s=button('Save',save,'dn-primary'),r=button('Restore last-good',restore,'dn-restore');s.disabled=!p;r.disabled=!p||p.revision===0||state.dirty;
        const w=button('WRITE — Planned',null),render=button('RENDER — Blocked',null);w.title='Creative Pipeline ยังไม่เปิดใช้';render.title='Native runtime / voice / media / cache ยังไม่ผ่าน qualification';footer.append(s,r,w,render);
    }
    paint();dialog.showModal();work(async()=>{await list();const first=state.rows.find(r=>r.mode===state.mode);if(first)await open(first.id);say('พร้อมทดลอง Workspace · ยังไม่เรียก LLM หรือ Render');});
}
app.registerExtension({name:'H3.Director.NEXT.Shell',nodeCreated(node){if(node.comfyClass!==CLASS&&node.type!==CLASS)return;const widget=node.addWidget('button','Open Director NEXT','',()=>openStudio(),{serialize:false});if(widget)widget.serialize=false;}});
