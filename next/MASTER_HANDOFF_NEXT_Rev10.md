# H3 Director Studio NEXT — Master Handoff Revision 10

Date: 2026-12-02 (Asia/Bangkok).
Version: 0.2.1-dev-first-render-integration
Branch: director-next
Base commit: dc0bdf4309d8527065e28d6944ba0202a4963a9b
Release commit: the commit introducing this document and complete runtime; resolve with git rev-parse HEAD after pull.
Native baseline: f8ed819583df839167f43dc30a8abb67d20e06be
Legacy baseline: c757384a2f60daca72f43b1bb7fd8cc24b79fc58

## Scope and previous checkpoint

The 0.2.0 preview reached live LM Studio completion but rejected valid identity aliases with a leading @. No real render was obtained. The previous exact-base overlay package was prepared offline; this Git release integrates the runtime itself, preserving production storage and the legacy engine. Public handoff omits raw private logs, asset identifiers and LAN configuration. Revision 9 remains the architecture/history checkpoint; do not restart the roadmap.

## Changes

- Independent writer_contract.py: normalize exact/unambiguous case-folded tags with optional single @, reject unknown or non-identity speaker, alias collisions and invalid subsets. Explicit quoted Thai dialogue locks and speaker ownership are retained. TALK default 60, scene-level flexible line target; no quoted words does not mean silent. Brief silence/TALK OFF conflicts with quoted speech are explicit.
- creative.py: canonical output contract, one bounded output validation repair, replay JSON without LLM, stable S identifiers based on actual subject mapping, prefer voice-safe grouping before fallback; timing remains estimate.
- native_trial.py: pinned five Native source Git blob hashes, real Native plan/ref parser, explicit duplicate workflow target, guarded dry-run mode. Existing Native engine remains unchanged. UI transaction/readback and restore; pin auto, voice speaking, cache off, full range. Manual evidence check verifies dry-run frame count, duration, hop count, attached voices, compiled Native Audio/Subject bindings, Thai dialogue and speaker IDs. The pasted evidence must be user-confirmed from the same immediately preceding dry run. No queue calls. Only dry_run off is enabled after the evidence check, with explicit user confirmation.
- Installer supports the complete 0.2.1 runtime manifest and 0.2.0/earlier known managed packages, stages and executes the new synthetic regression before replacing runtime. Runtime-only copy and previous package backup remain. No production or library writes. Use the overlay's own rollback if it was installed separately before the Git update.
- No extra UI roadmap, no new native renderer, no Lite source copied, no edits to main/legacy branch. The Lite research informed line-density and native-language intent, not its implementation.

## Validation and blockers

Earlier offline writer contract tests 6/6 and staged integration tests 3/3 passed on reconstructed verified baseline creative/bridge with fixture foundation/native parser. The Git-specific synthetic regression fixture 3/3 passed against the same staged integration modules; its exact Git blob was checked. Complete browser/Windows deployment/full regression, real LM Studio after fix, installed Native source and GPU remain unverified. Installer performs staged Python syntax and synthetic regression; Node JS syntax check if available. These tests are not render certification.

Native row voice gating is hop-level, not speaker-level. A visible non-speaker's attached voice or inherited RefMod audio can still block the first trial. Do not guess ordinal or disable voices to force approval. Timing is continuous-join estimate until actual Native dry run; strict gate can reject mismatches. Native dry run does not guarantee quality or actual GPU success. User must manually Queue a separate saved duplicate. No automated queue endpoint or queue_enabled switch.

## Immediate next action

Pull director-next in separate development checkout; close ComfyUI and deploy only next using its installer. Use FILM 20s max hop 12, TALK 60, existing verified cast/voice references, bar conversation with no prewritten words. WRITE and Save; use Apply Native DRY RUN only, manually Queue duplicate, paste real info and voice lines, verify and manually Queue render after approval. Inspect actual MP4 duration/fps, identity, speaker/voice, lip sync and continuity. Stop at first actual failure and fix integration as one coherent change. No new release claim before evidence. Update Master Handoff at every release.
