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

export function openStudio(){
    if(active?.isConnected){active.focus();return;}
    loadCss();const dialog=el('dialog','','dn-shell');active=dialog;
    const state={mode:'film',p:null,rows:[],selected:{},version:'...',dirty:false,busy:false,probe:null,warnings:[]};
    const header=el('header','','dn-header'), tabs=el('nav','','dn-tabs'), toolbar=el('div','','dn-toolbar');
    const layout=el('div','','dn-layout'), left=el('section','','dn-panel'), center=el('section','','dn-panel'), right=el('section','','dn-panel');
    const status=el('div','กำลังเปิด NEXT…','dn-status'), footer=el('footer','','dn-footer');
    const title=el('div','','dn-brand');title.append(el('strong','H3 Director Studio'),el('span','NEXT','dn-next'),el('small','Development preview','dn-muted'));
    const version=el('small','','dn-muted');header.append(title,version,button('×',()=>close(),'dn-close'));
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
        left.append(el('h3','Active REFS'),el('p','ทดลองจัดรายการอ้างอิงด้วย ID เท่านั้น ยังไม่เชื่อม Asset Library หรือไฟล์ Native','dn-muted'));
        center.append(el('h3','Creative Workspace'));
        const p=state.p;
        if(!p){center.append(el('p','สร้าง Production ใหม่ หรือเลือกงานที่มีอยู่ เพื่อเริ่มทดลอง Workspace','dn-empty'));}
        else {
            for(const r of p.refs){const card=el('div','','dn-ref');card.append(el('strong',typeof r.label==='string'&&r.label?r.label:r.asset_id),el('small',r.asset_id,'dn-muted'),button('×',()=>{p.refs=p.refs.filter(x=>x.id!==r.id);state.dirty=true;paint();},'dn-remove'));left.append(card);}
            const refId=input('','asset-id (a-z, 0-9, _ , -)'),label=input('','ชื่อสำหรับแสดงผล');
            left.append(field('Asset ID',refId),field('Label',label),button('+ Add test REF',()=>{const id=refId.value.trim();if(!/^[a-z][a-z0-9_-]{0,63}$/.test(id)||/^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/.test(id)){say('Asset ID ไม่ถูกต้อง (ใช้ตัวเล็กและตัวเลข)',true);return;}p.refs.push({id:newId('ref'),asset_id:id,label:label.value.trim()});state.dirty=true;paint();}));
            const name=input(typeof p.settings.title==='string'?p.settings.title:'','ตั้งชื่อ Production');name.oninput=()=>{p.settings.title=name.value;dirty();};
            const brief=area(p.brief,'พิมพ์บรีฟภาษาไทย เช่น เจย์กับนนท์เจอกันครั้งแรกในบาร์ 20 วิ');brief.className='dn-brief';brief.oninput=()=>{p.brief=brief.value;dirty();};
            center.append(field('ชื่อ Production',name),field('Production Brief',brief));
            const chat=el('div','','dn-chat');for(const msg of p.chat){chat.append(el('p',typeof msg?.text==='string'?msg.text:JSON.stringify(msg)));}if(!p.chat.length)chat.append(el('p','ยังไม่มี Notes','dn-muted'));
            const note=area('','บันทึกแนวคิด / ข้อกำกับ (ยังไม่เรียก AI)');
            const send=button('Add note',()=>{if(!note.value.trim())return;p.chat.push({role:'user',text:note.value.trim()});state.dirty=true;paint();});
            note.oninput=()=>{send.disabled=!note.value.trim();};send.disabled=true;
            center.append(el('h4','Creative notes · local only'),chat,note,send);
            const script=area(typeof p.draft.script==='string'?p.draft.script:'','พื้นที่เก็บ Script ที่พิมพ์เอง');script.oninput=()=>{p.draft.script=script.value;dirty();};center.append(field('Manual Script Draft',script));
        }
        right.append(el('h3','Production Inspector'),el('p','Phase 1 P2 · UI Shell','dn-muted'));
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
