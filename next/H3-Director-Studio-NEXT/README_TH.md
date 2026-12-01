# H3 Director Studio NEXT — Foundation P1

Version `0.1.0-dev-foundation-p1` · integration-test-required. Independent package, no UI or native rendering yet. Does not register a duplicate node or route. Do not install the entire legacy fork a second time. MIT; independent implementation, no Lite source copied.

## ทดลองแบบไม่แก้ ComfyUI

```powershell
python -m unittest discover -s tests -v
python probe_native.py --port 8188
```

Use the Python executable already available on the local machine (ComfyUI venv/embedded Python if applicable). `probe_native.py` only GETs localhost object_info; output may be copied to support, not a render proof. It can accept `--fixture object_info.json`. Native schema presence does not establish installed SHA, voice/member support or runtime compatibility. No automatic queue or render; `queue_allowed` always false. `Store` uses a caller-chosen NEXT-only directory, not native media settings. Save uses revision CAS, atomic file replace, a last-good version, and exclusive lock. A leftover lock requires offline recovery after checking no writer runs. This is not a crash-journal or multi-user DB. Full typed scene/beat/dialogue/voice and UI are later phases.

`bridge.export_candidate` accepts explicit native plan fixtures and a Comfy API graph snapshot; it only replaces `shot_plan` and `ref_plan` in a copy, preserves connections/settings and exposes stale-dependency checks. It does not certify graph execution, compile creative IR, verify file loading, native parser, strict voice, actual cache, output timing, or MV/SWAP/Hand-tie. Static timing arithmetic is baseline continuous join only. Do not queue exported graphs as if certified. Runtime test must use real installed ComfyUI/native, with explicit user consent.

Legacy branch remains untouched. New code under `next/H3-Director-Studio-NEXT` only. Source comparison and local tests precede next increments. No deploy needed for this CLI spike; later package installer must use separate target and verified manifest/rollback. No dependency installation required beyond Python 3.10+ standard library.
