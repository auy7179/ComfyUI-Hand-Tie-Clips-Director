# H3 Director Studio NEXT — Phase 1 P2

Version `0.1.1-dev-interactive-shell-p2` · integration-test-required. UI shell and independent production storage, NOT an AI Writer or renderer. Native and legacy Director remain unchanged. MIT; independent implementation, no Lite source copied.

## เปิดใช้บน Windows (ไม่ต้องไล่โค้ด)

1. Extract the entire release ZIP outside `custom_nodes`, or use the `next` directory of the `director-next` checkout. Keep installer and package together. Do not install the whole fork again. Run `CHECK_VERSION.cmd`, enter the intended ComfyUI root (contains `main.py` and `custom_nodes`), and verify the printed target. `NEXT_COMFY_ROOT` and `NEXT_PYTHON` override prompts; known embedded Python/venv locations are searched before asking for a full executable path. The default offered root is Pixaroma; select another root if using Dasiwa or another install.
2. Close ComfyUI completely, run `DEPLOY_NEXT.cmd`, use the same root, type `DEPLOY` only if CHECK OK and target correct. Restart ComfyUI, open its local browser URL (127.0.0.1 or localhost, actual port), Ctrl+Shift+R.
3. Add node by searching `H3 Director Studio NEXT` (category H3 Director NEXT). Click `Open Director NEXT`. No model wiring or Queue needed to open the launcher. It has no rendering outputs.
4. Create FILM / CLIP production, title, Thai brief, test ref (Asset ID `jay`, Label `JAY`), Add note, manual Script. Click Save. Switch to MUSIC VIDEO, create another production, enter a different brief and Save; then return to FILM. Repeat SWAP, close/reopen, reload. Confirm previous drafts and refs are retained. Unsaved edits need Save or explicit discard; unsubmitted note/ref inputs are not persisted.
5. Click Check Native. The live `/object_info` schema is read only, not a sampling test. Compatible shape does NOT prove installed SHA, actual member/voice/cache compatibility, or queue readiness. WRITE/RENDER stay disabled. REFS are test IDs, not a real media library; Notes are not LLM chat. Planned inspector rows are not functional controls.
6. If problems, send screenshot of the modal status, ComfyUI startup console and CHECK result. To revert, close ComfyUI, run `ROLLBACK_NEXT.cmd`, select same root and type `ROLLBACK`. First-install rollback archives the installed package; later rollback restores the prior managed package. NEXT production data is left intact.

## Developer notes

Local-only `/director_next/v1/studio` POST with loopback peer/host, same-origin checks and custom header; no new queue routes or graph mutation. LAN/proxy/remote browser sessions deliberately unsupported in P2. Data is stored under ComfyUI user directory `director_next/productions` (per-production JSON, revision CAS, explicit last-good restore). A leftover lock requires offline inspection. UI uses a scoped dialog and unique node identity; schema v1 unchanged from P1. No asset migration, provider credentials, private media or legacy changes.

Installer copies only runtime allowlist plus manifest, verifies SHA-256 before/after, stores prior package outside custom_nodes (`user/director_next_install_backups` under chosen root). No source overwrite, no cache changes. Only one install/rollback at a time, ComfyUI closed. Not crash-journaled; stop and inspect backups if interrupted. Legacy deployment scripts must never target NEXT.

Optional developer verification: `python -m unittest discover -s tests -v` inside package (aiohttp installed by ComfyUI); `node --check web/studio.js`; `python tests/browser_smoke.py` requires Playwright/Chromium, uses a mocked Comfy frontend and real local test API, not GPU. `probe_native.py --port 8188` remains available in source. Python 3.10+ installer uses stdlib. Actual Windows launcher, live ComfyUI frontend and GPU integration still require acceptance.
