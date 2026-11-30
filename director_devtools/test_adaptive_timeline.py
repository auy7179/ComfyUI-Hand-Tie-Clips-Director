"""Offline checks for Director Preview 3; does not load ComfyUI or a model."""
import ast
import importlib.util
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for name in ("director_story.py", "planner.py", "routes.py"):
    ast.parse((root / name).read_text(encoding="utf-8"), filename=name)

spec = importlib.util.spec_from_file_location("director_story", root / "director_story.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
p = {"target": 30, "maxHop": 12}
labels = ["7 s", "12 s", "11 s"]
assert d.adaptive_request(p, 3) == p
assert d.adaptive_labels(labels, 3, 30, 12) == labels
for fn, args in [
    (d.adaptive_request, (p, 2)),
    (d.adaptive_request, ({"target": 30, "maxHop": 31}, 3)),
    (d.adaptive_labels, (["7 s", "13 s", "10 s"], 3, 30, 12)),
    (d.adaptive_labels, (["7 s", "12 s", "10 s"], 3, 30, 12)),
    (d.adaptive_labels, (["7s", "12 s", "11 s"], 3, 30, 12)),
]:
    try:
        fn(*args)
    except ValueError:
        pass
    else:
        raise AssertionError(args)
raw, err = d.apply_duration_contract('{"shots":[{"beat":"a"},{"beat":"b"},{"beat":"c"}]}', labels)
assert not err and [s["duration"] for s in json.loads(raw)["shots"]] == labels
assert d.apply_duration_contract('[{"duration":"10 s"},{},{}]', labels)[1]
assert d.apply_duration_contract('[{}]', labels)[1]
assert d.apply_duration_contract("bad json", labels)[1]
assert "Hop 2: 12 s; 50–80 beat words" in d.duration_contract_text(labels, {"12 s": (50, 80, 0, 1)})
print("PASS 12 Python helper checks and Python syntax")
