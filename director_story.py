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
