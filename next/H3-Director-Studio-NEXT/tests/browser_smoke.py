"""Optional Chromium fixture smoke. Requires playwright + installed chromium; no Comfy or GPU."""
import asyncio
import importlib
import os
import sys
import tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
mod = importlib.import_module(ROOT.name + '.studio_api')

async def main():
    with tempfile.TemporaryDirectory() as tmp:
        routes = web.RouteTableDef()
        mod.register(routes, tmp)
        @routes.get('/')
        async def index(_):
            return web.Response(text='''<!doctype html><html><body><button id="open">Open node widget</button><script type="module" src="/extensions/next/studio.js"></script></body></html>''', content_type='text/html')
        @routes.get('/scripts/app.js')
        async def app(_):
            return web.Response(text="export const app={registerExtension(e){const n={comfyClass:'DirectorNextStudio',addWidget(t,l,v,fn){document.querySelector('#open').onclick=fn;return {}}};e.nodeCreated(n)}};", content_type='application/javascript')
        @routes.get('/scripts/api.js')
        async def api(_):
            return web.Response(text='export const api={fetchApi:(path,opts)=>fetch(path,opts)};',content_type='application/javascript')
        @routes.get('/object_info/HandTieClips')
        async def info(_):
            return web.json_response({'HandTieClips':{'input':{'required':{k:['STRING'] for k in ['model','clip','vae','audio_vae','shot_plan','ref_plan']}}}})
        app=web.Application();app.add_routes(routes);app.router.add_static('/extensions/next/', ROOT/'web')
        runner=web.AppRunner(app);await runner.setup();site=web.TCPSite(runner,'127.0.0.1',0);await site.start()
        port=site._server.sockets[0].getsockname()[1]
        try:
            async with async_playwright() as pw:
                browser=await pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox'])
                page=await browser.new_page(viewport={'width':1440,'height':1000}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('dialog',lambda d:d.accept())
                await page.goto(f'http://127.0.0.1:{port}/');await page.get_by_text('Open node widget').click();await expect(page.locator('.dn-status')).to_contain_text('พร้อมทดลอง')
                await page.get_by_text('+ New Production',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('สร้าง Production')
                await page.get_by_label('ชื่อ Production').fill('After Last Night')
                await page.get_by_label('Production Brief').fill('เจย์กับนนท์พบกันที่บาร์ 20 วิ')
                await page.get_by_text('Advanced · Test ID',exact=True).click();await page.get_by_label('Asset ID',exact=True).fill('jay');await page.get_by_label('Label',exact=True).fill('JAY');await page.get_by_text('+ Add test REF').click()
                await page.get_by_placeholder('บันทึกแนวคิด / ข้อกำกับ (ยังไม่เรียก AI)').fill('กล้องค่อยๆ เปิดเผยสีหน้า');await page.get_by_text('Add note',exact=True).click()
                await page.locator('summary').get_by_text('Manual Script Draft',exact=True).click();await page.get_by_label('Manual Script Draft').fill('NONT looks at JAY.');await page.get_by_role('button',name='Save',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('revision 1')
                await page.get_by_text('MUSIC VIDEO',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('MUSIC VIDEO')
                await page.get_by_text('+ New Production',exact=True).click();await page.get_by_label('Production Brief').fill('MV แรกพบ');await page.get_by_role('button',name='Save',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('revision 1')
                await page.get_by_text('SWAP',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('SWAP');await page.get_by_text('+ New Production',exact=True).click();await page.get_by_label('Production Brief').fill('SWAP test');await page.get_by_role('button',name='Save',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('revision 1')
                await page.get_by_text('FILM / CLIP',exact=True).first.click();await expect(page.get_by_label('Production Brief')).to_have_value('เจย์กับนนท์พบกันที่บาร์ 20 วิ');await expect(page.locator('.dn-ref')).to_contain_text('JAY');await expect(page.get_by_label('Manual Script Draft')).to_have_value('NONT looks at JAY.');await expect(page.locator('.dn-chat')).to_contain_text('กล้องค่อยๆ เปิดเผยสีหน้า')
                await page.get_by_text('Check Native',exact=True).click();await expect(page.locator('.dn-status')).to_contain_text('ตรวจ Native schema แล้ว');await expect(page.locator('.dn-ok')).to_have_text('Schema: compatible_shape');await expect(page.get_by_text('RENDER — Blocked')).to_be_disabled();await expect(page.get_by_text('WRITE — Planned')).to_be_disabled()
                if os.getenv('NEXT_SCREENSHOT'):await page.screenshot(path=os.environ['NEXT_SCREENSHOT'])
                await page.get_by_label('Production Brief').fill('unsaved');await page.get_by_text('MUSIC VIDEO',exact=True).click();await expect(page.get_by_label('Production Brief')).to_have_value('MV แรกพบ')
                await page.get_by_text('FILM / CLIP',exact=True).first.click();await expect(page.get_by_label('Production Brief')).to_have_value('เจย์กับนนท์พบกันที่บาร์ 20 วิ')
                await page.reload();await page.get_by_text('Open node widget').click();await expect(page.get_by_label('Production Brief')).to_have_value('เจย์กับนนท์พบกันที่บาร์ 20 วิ')
                await page.get_by_text('Restore last-good').click();await expect(page.locator('.dn-status')).to_contain_text('revision 2');await expect(page.get_by_label('Production Brief')).to_have_value('');await page.get_by_text('MUSIC VIDEO',exact=True).click();await expect(page.get_by_label('Production Brief')).to_have_value('MV แรกพบ')
                assert not errors, errors
                await browser.close()
                print('Chromium fixture smoke PASS: node launcher, all three modes, REFS/brief/notes/script, save/switch/reload/discard/restore, probe and blocked render.')
        finally: await runner.cleanup()

if __name__=='__main__': asyncio.run(main())
