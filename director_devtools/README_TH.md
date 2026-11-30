# Director Dev Tools (preview)

ใช้เฉพาะ clone ของ auy7179/ComfyUI-Hand-Tie-Clips-Director. ไม่มี fetch, pull, push หรือ upstream mutation ใน Deploy tool.

1. GitHub Desktop: เลือก `director-preview3-adaptive-timeline`, Fetch origin / Pull origin.
2. เปิดโฟลเดอร์ director_devtools แล้วรัน CHECK_VERSION.cmd (dry-run).
3. ปิด ComfyUI, รัน DEPLOY_DEV.cmd, พิมพ์ DEPLOY. เป็น Preview 3 Alpha integration test ไม่ใช่ Stable release.
4. Restart ComfyUI / Ctrl+Shift+R. ตรวจ Standard, AI Assist, RefMod, Writer, MV.
5. หากมีบั๊ก ปิด ComfyUI และรัน ROLLBACK.cmd พิมพ์ ROLLBACK.

DEPLOY_STABLE.cmd ใช้ remote-tracking director-stable จาก fetch ล่าสุด แม้เปิดโฟลเดอร์จาก Preview 3 (อย่าใช้สำหรับการทดสอบ Preview 3). ไม่ใช้ไฟล์ dirty จาก working tree. Python ใช้ Pixaroma Embedded; override DIRECTOR_PYTHON และ DIRECTOR_TARGET ผ่าน environment variables ถ้าตำแหน่งต่างจากค่าเริ่มต้น. ต้องมี Python 3.9+ และ Git.

การติดตั้งครั้งแรกต้องเป็น HF1.2 ที่ตรงกับ baseline 3034668. ตรวจ byte content ของไฟล์ที่จะเปลี่ยนก่อนเขียน (อนุญาต CRLF/LF สำหรับ UTF-8 เท่านั้น). Backup อัตโนมัติเก็บนอก custom_nodes ใน director_studio_backups/git-deploy; rollback ตรวจ SHA-256 ก่อนคืนไฟล์. ไม่แตะ local LLM config, legacy DIRECTOR_BUILD.json, model weights, workflow, .git, docs, devtools. Runtime allowlist มีขอบเขตจำกัด: ตรวจรายการ Excluded ทุกครั้ง. DIRECTOR_GIT_DEPLOY.json เป็นสถานะ local ใหม่; legacy manifest ไม่ได้อัปเดต จึงห้ามใช้ installer ZIP เก่าทับหลังเริ่ม Git deployment. ไม่ commit ไฟล์ local state/config. ไม่รับประกันการ recovery อัตโนมัติถ้าเครื่องดับกลางการเขียน; transaction backup ยังอยู่. ต้องปิด ComfyUI และไม่รันหลาย deployment พร้อมกัน.

ทดสอบกลไกกับสำเนา installed HF1.2 และ local Git fixture: dry-run, apply, config preservation, drift rejection, byte-identical rollback. Windows launcher, actual upstream merge deployment และ ComfyUI runtime ยังรอทดสอบ. Manual full backup/release packaging ยังไม่รวม.

## Preview 3 Alpha

`CHECK_VERSION.cmd` และ `DEPLOY_DEV.cmd` บน branch นี้ชี้ไปที่ `origin/director-preview3-adaptive-timeline` โดยตรง ไม่ใช่ director-dev; ต้อง Fetch/Pull ใน GitHub Desktop ก่อนรัน ตัว deploy อ่าน committed remote-tracking ref ไม่ใช่ working tree. หากมี Local drift ให้หยุดและตรวจไฟล์ก่อน ห้าม discard หรือ force โดยอัตโนมัติ. `ROLLBACK.cmd` ใช้คืน deployment ล่าสุดจาก backup เดิม. Baseline manifest เคยแสดง `0.3.0-dev-preview3-alpha` และยังต้อง integration test.

ก่อนทดสอบ Adaptive Timeline สามารถรัน `node director_devtools/test_adaptive_timeline.mjs` (ต้องมี Node.js) และ `python director_devtools/test_adaptive_timeline.py` จาก root ของ clone. การผ่าน test ไม่ได้ยืนยันผล Render จริง.

## Preview 3.0.1 — Ref Plan Preview (increment A)

Thai/EN explicit Max Hop parser และ AI Ref suggestion ราย Hop หลัง Approve Story & Direction ผ่าน Native Writer connection (stage director_refs). เฉพาะ Motion Context ไม่มี master audio. กด Plan REFS ใน AI ASSIST. Card แสดง tags ตามลำดับ, presence, join, voice intent และ missing assets; Copy หรือ Keep Native. **ยังไม่ Apply อัตโนมัติ** ไม่เปลี่ยน SCRIPT/REFS/RefMod/เสียง/Cache, ไม่เปิด allowRefRewrite, ไม่เปลี่ยน pin/cut. Metadata ไม่รับประกันไฟล์โหลดจริงหรือภาพตรง; voice risk ต้องแก้ก่อน safe apply. Dynamic Hop count, approval/apply/undo, Voice Guardian, scene-aware Guardian, exact timing และ runtime tests ยัง pending.

เพิ่ม tests `node director_devtools/test_timing_intent301.mjs`, `node director_devtools/test_ref_plan_preview.mjs`, `python director_devtools/test_ref_plan_preview.py`. CHECK_VERSION/DEPLOY_DEV branch เดิม; backup/rollback เดิมไม่เปลี่ยน. Manifest `0.3.1-dev-preview3.0.1-ref-plan-preview` เป็น integration preview เท่านั้น.

## REFS Workspace — compact review increment

UI overlay only: role/subject/search filters, linked owner and schedule summaries, configured voice indicator, collapsible configured refs and continuity cards, Advanced MP/curve. Native rail order, values, callbacks and RefMod replacement unchanged. Filtering is presentation only; missing-image and invalid rows remain visible. Schedule is register metadata, not effective shot.refs. Run `node director_devtools/test_refs_workspace.mjs`. Manifest 0.3.1-dev-preview3.0.1-refs-workspace; same CHECK/DEPLOY/ROLLBACK scripts. Browser and runtime verification required.

## Stabilization A

Correct Thai half-minute and explicit non-MV intent; master audio retains precedence. Same-Subject identity tags must have consistent presence, client schema exact, configured metadata coverage. Static Native preflight guards explicit-empty restart and incompatible join at draft/apply, reports uncertain media/voice/cache as warnings. No automatic REFS schedule, audio changes, or renderer changes. Run `node director_devtools/test_stabilization_a.mjs`, `node director_devtools/test_native_preflight.mjs`, and `python director_devtools/test_ref_plan_preview.py`.

CHECK now checks unchanged managed Director overlay paths (union of baseline-to-old/new diffs), even for no-op updates; protected/private and unmanaged Native baseline paths are excluded. Deploy and rollback verify byte readback. Full crash-recovery journal and complete unmanaged Native integrity check remain pending. Test: `python director_devtools/test_deploy_managed.py`.

AI Assist Apply now uses `native_transaction.js`: compare complete captured snapshot including mode, verify plan and protected fields after adapter write, verify rollback and retain backup on failure. AI Assist cannot apply unexpected master-audio extra fields; Native MV remains separate. `node director_devtools/test_native_transaction.mjs`. Other Native write adapters remain unchanged.

## Foundation B — reference facts / Hop Inspector (Lite-inspired, independent implementation)
Director now compiles stable Subject IDs, identity plate groups, asset relationships and unchanged locked/context text from the existing Native register; the LLM writes creative beats. Native still owns final Picture/Audio ordinals, subject definitions, RefMod expansion, timing, voice gate and rendering. No automatic reference scheduling or silent audio writes. AI ASSIST checks profile/inherited voice facts during Write and before Apply; drafts from older versions must be regenerated. Existing legacy array register protection now preserves the array shape. No changes to Native writer/engine or Python routes. REFS Workspace and ASSIST share role normalization; explicit unknown roles stay unknown. Only Motion Context with explicit shot_plan, known hop_script, no master audio/swap supports the new optional Hop Inspector. Check files queries existing /h3_ref_chain/files catalogs only when clicked; catalog presence is not media decoding, actual voice output or cache validation. Hand-tie, Sand Tie, MV and swap render paths unchanged. UI session state only; no hidden native writes. Test: node director_devtools/test_reference_compiler.mjs and test_refs_workspace.mjs. Re-check local CHECK_VERSION, deploy and rollback as before. Full real ComfyUI browser/LLM/GPU regression pending.
## 0.3.2-dev-asset-workspace-a
REFS = current Native register. Asset Library = on-demand browser over existing Reference Bible + Asset Profiles; existing storage remains authoritative. Open from REFS or shared STANDARD/AI ASSIST header. Filter by role, Image/RefMod, active state, search, 48-card pages; profile edits use existing editor, wardrobe/pose/style preset shortcuts open existing Visual Preset Studio. RefMod remains Workbench. Native Bible GET may perform its normal seeding/cleanup. No new database or migration, no copied GPL source. Use appends one row and for characters a new free Subject; no replacing current cast; wardrobe/bodyshape/pose require confirmed active identity. Product/prop/location remain unbound in this version. Detach exact unique row only, refuses cited tags/direct ordinals and last identity with dependent assets. Native shot.refs remains unchanged. Explicit confirmation, fresh bank/profile check, guarded readback/rollback. Existing native controls unchanged. Pending Native WRITE/active STANDARD or ASSIST blocks Library writes. This is not a GPU render lock or full effective media validation. Check Hop Inspector, regenerate stale drafts; use CHECK_VERSION, DEPLOY_DEV, ROLLBACK. Full browser / GPU test pending. Tests: test_asset_library_model.mjs, test_asset_library_ui.mjs.
