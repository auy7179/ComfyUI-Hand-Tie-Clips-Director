"""Optional story-first contract for Native write_propose; no render or reference writes."""
import json
import re

STORY_FIELDS = ("title", "synopsis", "continuity")
BEAT_FIELDS = ("location", "time", "start", "action", "acting", "end", "light_source", "sound")

def story_schema(hops):
    def fields(names):
        return {k: {"type": "string", "minLength": 1, "maxLength": 4000} for k in names}
    beat = {"type": "object",
            "properties": {"hop": {"type": "integer", "minimum": 1, "maximum": hops}, **fields(BEAT_FIELDS)},
            "required": ["hop", *BEAT_FIELDS], "additionalProperties": False}
    return {"type": "object",
            "properties": {**fields(STORY_FIELDS),
                           "beats": {"type": "array", "minItems": hops, "maxItems": hops, "items": beat}},
            "required": [*STORY_FIELDS, "beats"], "additionalProperties": False}

def story_instruction(hops):
    return (
        "STORY-FIRST PROPOSAL EXTENSION: additionally return a top-level story object. "
        "It is the story and scene breakdown, not a native preset recommendation. "
        "Do not choose catalog IDs, camera preset names, FIX values, or change reference metadata. "
        "Keep the user's language for readable story fields and preserve exact supplied dialogue. "
        "Use established cast/wardrobe/location/voice references; if an unreferenced location is needed, "
        "describe it as a proposed fictional location, never invent an @reference tag. "
        "Make each event, physical start/end state, acting, actual light source and sound concrete. "
        "Maintain location, time, light source, props and physical state across continuous joins; "
        "explain any intentional transition. A silent character may still have room tone or foley. "
        "Use explicit descriptions, not presets, and align the native continuity sheet with the story. "
        f"Include exactly {hops} beats, one per approved nominal Hop, in ascending hop order. "
        'story = {"title":"...", "synopsis":"...", "continuity":"...", "beats":['
        '{"hop":1,"location":"...","time":"...","start":"...","action":"...","acting":"...",'
        '"end":"...","light_source":"...","sound":"..."}]}. '
        "Retain the other required native proposal fields. Do not output shot_plan or ref_plan."
    )

def story_errors(story, hops, known_tags=None):
    if not isinstance(story, dict):
        return ["missing structured story object"]
    def valid(value):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= 4000
    errors = ["missing/invalid story." + k for k in STORY_FIELDS if not valid(story.get(k))]
    beats = story.get("beats")
    if not isinstance(beats, list) or len(beats) != hops:
        return errors + [f"story must contain exactly {hops} ordered beats"]
    for i, beat in enumerate(beats, 1):
        if not isinstance(beat, dict) or type(beat.get("hop")) is not int or beat.get("hop") != i:
            errors.append(f"story Hop {i}: missing or wrong order")
            continue
        errors.extend(f"story Hop {i}: missing/invalid {k}" for k in BEAT_FIELDS if not valid(beat.get(k)))
    encoded = json.dumps(story, ensure_ascii=False)
    if len(encoded) > 60000:
        errors.append("story content exceeds 60000 characters")
    if known_tags is not None:
        unknown = sorted(set(re.findall(r"@([A-Za-z0-9_][A-Za-z0-9_-]*)", encoded)) - set(known_tags))
        errors.extend("unknown story REFS tag @" + tag for tag in unknown[:20])
    return errors


def adaptive_labels(labels, hops, target=None, cap=30):
    """Director-only timing boundary; never changes the Native duration widget."""
    if (not isinstance(labels, list) or type(hops) is not int
            or not 1 <= hops <= 24 or len(labels) != hops
            or type(cap) is not int or not 5 <= cap <= 30):
        raise ValueError("Invalid adaptive timing shape")
    allowed = {f"{n} s": n for n in range(5, cap + 1)}
    if any(not isinstance(x, str) or x not in allowed for x in labels):
        raise ValueError("Unsupported adaptive duration or Max Hop exceeded")
    if target is not None and (type(target) is not int or sum(allowed[x] for x in labels) != target):
        raise ValueError("Adaptive durations must add up to target nominal seconds")
    return list(labels)


def adaptive_request(value, hops):
    if (not isinstance(value, dict) or type(value.get("target")) is not int
            or not 5 <= value["target"] <= 720
            or type(value.get("maxHop")) is not int
            or not 5 <= value["maxHop"] <= 30
            or not 1 <= hops <= 24
            or not hops * 5 <= value["target"] <= hops * value["maxHop"]):
        raise ValueError("Invalid adaptive story timing request")
    return {"target": value["target"], "maxHop": value["maxHop"]}


def adaptive_story_instruction(timing, hops):
    return (
        "ADAPTIVE TIMELINE: plan the actual acting, prop handling, scene changes and dialogue first. "
        f"Return a top-level director_durations array of exactly {hops} duration labels, "
        f"each an integer from 5 to {timing['maxHop']} seconds in the form '8 s', "
        f"summing to {timing['target']} nominal seconds. Assign more time to complex events, "
        "keep simple events concise, do not introduce unnecessary actions or force a cut at a Hop boundary. "
        "The provisional Hop count is fixed for this proposal; time allocation is NOT approved yet. "
        "Do not invent dialogue or move exact locked dialogue. If the activity needs longer, propose a plausible time compression."
    )


def duration_contract_text(labels, table):
    lines = ["APPROVED PER-HOP TIMING (not the chain default). Preserve these labels in shot_plan.duration:"]
    for i, label in enumerate(labels, 1):
        band = table.get(label)
        detail = f"; {band[0]}–{band[1]} beat words" if band else ""
        lines.append(f"Hop {i}: {label}{detail}. Keep dialogue and action within this budget.")
    lines.append("No minimum spoken lines for silent hops with a named sound bed. Never add unauthorized speech. Do not restart continuous action at Hop boundaries.")
    return "\n".join(lines)


def apply_duration_contract(shot_text, labels):
    """Supply omitted duration only, reject contradictions before Native validation."""
    try:
        obj = json.loads(shot_text)
        shots = obj.get("shots") if isinstance(obj, dict) else obj
        if not isinstance(shots, list) or len(shots) != len(labels):
            return shot_text, ["Adaptive contract: incorrect shot count"]
        for i, (shot, label) in enumerate(zip(shots, labels), 1):
            if not isinstance(shot, dict):
                return shot_text, [f"Adaptive contract: invalid Hop {i}"]
            if shot.get("duration") not in (None, "", label):
                return shot_text, [f"Hop {i}: duration must be {label}"]
            shot["duration"] = label
        return json.dumps(obj, ensure_ascii=False), []
    except (ValueError, TypeError):
        return shot_text, ["Adaptive contract: invalid shot JSON"]
