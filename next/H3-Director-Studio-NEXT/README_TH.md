# H3 Director Studio NEXT — Phase 1 P3B

Version `0.1.3-dev-visual-refs-p3b` · integration-test-required. UI shell and independent production storage, NOT an AI Writer or renderer. Native and legacy Director remain unchanged. MIT; independent implementation, no Lite source copied.

## เปิดใช้บน Windows (ไม่ต้องไล่โค้ด)

1. Extract the entire release ZIP outside `custom_nodes`, or use the `next` directory of the `director-next` checkout. Keep installer and package together. Do not install the whole fork again. Run `CHECK_VERSION.cmd`, enter the intended ComfyUI root (contains `main.py` and `custom_nodes`), and verify the printed target. `NEXT_COMFY_ROOT` and `NEXT_PYTHON` override prompts; known embedded Python/venv locations are searched before asking for a full executable path. The default offered root is Pixaroma; select another root if using Dasiwa or another install.
2. Close ComfyUI completely, run `DEPLOY_NEXT.cmd`, use the same root, type `DEPLOY` only if CHECK OK and target correct. Restart ComfyUI, open its local browser URL (127.0.0.1 or localhost, actual port), Ctrl+Shift+R.
3. Add node by searching `H3 Director Studio NEXT` (category H3 Director NEXT). Click `Open Director NEXT`. No model wiring or Queue needed to open the launcher. It has no rendering outputs.
4. Create FILM / CLIP production, title, Thai brief, test ref (Asset ID `jay`, Label `JAY`), Add note, manual Script. Click Save. Switch to MUSIC VIDEO, create another production, enter a different brief and Save; then return to FILM. Repeat SWAP, close/reopen, reload. Confirm previous drafts and refs are retained. Unsaved edits need Save or explicit discard; unsubmitted note/ref inputs are not persisted.
5. Click Check Native. The live `/object_info` schema is read only, not a sampling test. Compatible shape does NOT prove installed SHA, actual member/voice/cache compatibility, or queue readiness. WRITE/RENDER stay disabled. P3A includes a read-only saved Reference Bible browser, Native thumbnail/member inspection and per-production selection metadata; Test IDs remain available under Advanced. Notes are not LLM chat. Planned inspector rows are not functional controls.
6. If problems, send screenshot of the modal status, ComfyUI startup console and CHECK result. To revert, close ComfyUI, run `ROLLBACK_NEXT.cmd`, select same root and type `ROLLBACK`. First-install rollback archives the installed package; later rollback restores the prior managed package. NEXT production data is left intact.

## Developer notes

Local-only `/director_next/v1/studio` POST with loopback peer/host, same-origin checks and custom header; no new queue routes or graph mutation. LAN/proxy/remote browser sessions deliberately unsupported in P2. Data is stored under ComfyUI user directory `director_next/productions` (per-production JSON, revision CAS, explicit last-good restore). A leftover lock requires offline inspection. UI uses a scoped dialog and unique node identity; schema v1 unchanged from P1. No asset migration, provider credentials, private media or legacy changes.

Installer copies only runtime allowlist plus manifest, verifies SHA-256 before/after, stores prior package outside custom_nodes (`user/director_next_install_backups` under chosen root). No source overwrite, no cache changes. Only one install/rollback at a time, ComfyUI closed. Not crash-journaled; stop and inspect backups if interrupted. Legacy deployment scripts must never target NEXT.

Optional developer verification: `python -m unittest discover -s tests -v` inside package (aiohttp installed by ComfyUI); `node --check web/studio.js`; `python tests/browser_smoke.py` requires Playwright/Chromium, uses a mocked Comfy frontend and real local test API, not GPU. `probe_native.py --port 8188` remains available in source. Python 3.10+ installer uses stdlib. Actual Windows launcher, live ComfyUI frontend and GPU integration still require acceptance.

## P3A — Real Asset browser acceptance

- Open + Asset Library in any saved Production. Saved Reference Bible at user/default/htc_sandtie/ref_bank.json and Director profiles at user/sandpies_th_en/character_registry.json are read without Native seed/prune/migration. Only saved entries appear, up to 2000; unregistered RefMods and separate voice library are not included yet. If missing, verify existing Native Bible and profile configuration; do not create or overwrite them from NEXT.
- Search and filter by type. View image thumbnails and RefMod Inspect members (native GETs may create thumbnail caches, no source media edits). Member selection remains a draft snapshot, not an actual Native per-hop override. Unknown or ambiguous roles require correction in existing library; wardrobe/pose/bodyshape require a confirmed identity already selected in NEXT. Voice metadata is displayed, not conditioned.
- Use JAY then NONT, choose a wardrobe and owner, inspect/select members, Save; verify cross-mode isolation/reload. Remove only local test ID if no longer needed. Detach cannot orphan dependent refs. Verify missing/broken thumbnails and refresh. Maximize/restore and resize the modal, collapse Manual Script Draft. Rename by editing the title and Save. No auto-save, Delete, standalone Voice Library, full Native Graph check, AI WRITE or RENDER yet. Existing P2 data and installer/rollback target are retained.


## P3B
- Member thumbnails: square grid, click to toggle, selected border/check, hover label. Active REFS: compact grid; click image to reopen the exact active asset and update selection/owner. RefMod add/edit automatically opens fresh header inspection; click images to choose and save. Save explicitly.
- Duplicate saved Production; no deletion or autosave. Check REFS compares current saved Bible/profile metadata to draft, warns about unresolved owner/voice/member header, not media or runtime certification. Voice no-reference is draft policy only; no voice attached. No changes to native graph.
- P3A acceptance reported by user; screenshots show members, assets and wardrobe owner. Voice metadata NONT.mp3 visible near JAY members: verify actual owner in original profile/Bible/RefMod; do not infer from filename or auto-reassign. Render and WRITE remain blocked.
