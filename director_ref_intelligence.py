"""Metadata-only hop reference review; never writes a Native plan."""
import json

def obj(props):
    return {"type":"object","properties":props,"required":list(props),"additionalProperties":False}

STR = {"type":"string"}
TAGS = {"type":"array","items":STR}
ROW = obj({"hop":{"type":"integer"}, "sceneId":STR,
           "joinIntent":{"type":"string","enum":["start","continuous","cut","unknown"]},
           "subjectsPresent":TAGS,"subjectsAbsent":TAGS,"subjectsUnknown":TAGS,
           "visualTags":TAGS,"voiceIntent":{"type":"string","enum":["silent","speaking","unknown"]},
           "faceReentry":{"type":"boolean"},"reason":STR})
SCHEMA = obj({"hops":{"type":"array","items":ROW},"missingAssets":TAGS})

def bounded(value, limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError("Invalid reference-plan text")
    return value.strip()

def inventory_for(register, metadata):
    if not isinstance(metadata,list) or len(metadata)>64:
        raise ValueError("Invalid reference inventory")
    by_tag = {r["tag"]:r for r in register}
    if len(by_tag)!=len(register):
        raise ValueError("Duplicate Native register tag")
    seen, out = set(), []
    for m in metadata:
        if not isinstance(m,dict):
            raise ValueError("Invalid reference metadata")
        tag = m.get("tag")
        if not isinstance(tag,str) or tag not in by_tag or tag in seen:
            raise ValueError("Unknown or duplicate inventory tag")
        seen.add(tag)
        r = by_tag[tag]
        role = str(m.get("type") or "auto")
        if role not in ("auto","identity","wardrobe","bodyshape","background","product","prop","pose_motion","style","helper","generic"):
            role = "auto"
        out.append({"tag":tag,"subject":r.get("subject"),"type":role,"configured":bool(r.get("file")),
                    "source":r.get("source"),"retention":r.get("retention"),"shots":r.get("shots"),
                    "voice":bool(r.get("voice") or m.get("voice")),"locked":bool(m.get("locked")),
                    "description":str(r.get("desc") or "")[:2000]})
    expected = {r["tag"] for r in register if r.get("file") or r.get("voice")}
    if not expected.issubset(seen):
        raise ValueError("Incomplete configured reference inventory")
    return out

def validate_plan(value, inventory, count):
    if not isinstance(value,dict) or set(value)!={"hops","missingAssets"}:
        raise ValueError("Invalid reference-plan object")
    rows = value["hops"]
    if not isinstance(rows,list) or len(rows)!=count or not 1<=count<=24:
        raise ValueError("Wrong reference-plan Hop count")
    allowed = {r["tag"] for r in inventory if r["configured"]}
    identities = {r["tag"] for r in inventory if r["type"]=="identity" and r["subject"] is not None}
    def tags(items, permitted):
        if not isinstance(items,list) or any(not isinstance(t,str) or t not in permitted for t in items):
            raise ValueError("Unknown, unconfigured or wrong-role reference tag")
        if len(set(items))!=len(items):
            raise ValueError("Duplicate reference tag")
        return items
    clean=[]
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict) or set(row)!=set(ROW["properties"]):
            raise ValueError("Invalid reference-plan Hop fields")
        if type(row["hop"]) is not int or row["hop"]!=i:
            raise ValueError("Hops must be ordered and complete")
        p,a,u=(tags(row[k],identities) for k in ("subjectsPresent","subjectsAbsent","subjectsUnknown"))
        if set(p)|set(a)|set(u)!=identities or len(p)+len(a)+len(u)!=len(identities):
            raise ValueError(f"Hop {i}: classify every known identity exactly once")
        states={}
        for state, group in (("present",p),("absent",a),("unknown",u)):
            for tag in group:
                subject=str(next(r["subject"] for r in inventory if r["tag"]==tag))
                if subject in states and states[subject]!=state:
                    raise ValueError("Conflicting presence for Subject "+subject)
                states[subject]=state
        visual=tags(row["visualTags"],allowed)
        if len(visual)>9 or set(visual)&set(a):
            raise ValueError(f"Hop {i}: too many rows or selected absent identity")
        if row["joinIntent"] not in (("start",) if i==1 else ("continuous","cut","unknown")):
            raise ValueError(f"Hop {i}: invalid scene join intent")
        if row["voiceIntent"] not in ("silent","speaking","unknown") or type(row["faceReentry"]) is not bool:
            raise ValueError(f"Hop {i}: invalid voice or face intent")
        clean.append({**row,"sceneId":bounded(row["sceneId"],80),"reason":bounded(row["reason"],500)})
    missing=value["missingAssets"]
    if not isinstance(missing,list) or len(missing)>24:
        raise ValueError("Invalid missing asset list")
    missing=[bounded(s,250) for s in missing]
    if any("@" in s for s in missing):
        raise ValueError("Missing assets must not invent tags")
    return {"hops":clean,"missingAssets":missing}

async def suggest(brief, *, complete_fn, register, metadata, hops):
    inventory=inventory_for(register,metadata)
    system=("Director reference scheduler. Return only schema JSON. Review metadata, not pixels. "
            "Use exact bare registered tags, only configured visual files. Never invent tags. "
            "Classify each known identity as present, absent or unknown once per Hop. A distant, blurred or partly visible person is present when identifiable, otherwise unknown, not absent merely because the face is unclear. First appearance is not face re-entry; set faceReentry only for an already seen person returning after occlusion or absence. All identity tags with the same subject number MUST share the same presence, even when only one plate is selected. Unknown roles are not identities. "
            "Select ordered visual references: identity where visible/re-entering; wardrobe for its wearer; "
            "dedicated product plate for product detail; background for new location where needed. "
            "Do not add absent identity or blindly repeat all references. Respect manual locks and explain uncertainty. "
            "Missing assets are plain text, no @tags. Respect explicit silence and exact dialogue. "
            "Voice and join are creative intent only, not Native settings. Start at Hop 1; "
            "continuous/cut/unknown afterwards; stable sceneId across same scene. Short reasons in requested language.")
    question=str(brief)[:48000]+"\nREFERENCE INVENTORY (metadata only): "+json.dumps(inventory,ensure_ascii=False)+"\nHop count: "+str(hops)
    feedback=""
    errors=[]
    for attempt in range(2):
        reply=await complete_fn([{"role":"system","content":system},{"role":"user","content":question+feedback}],schema=SCHEMA)
        try:
            if isinstance(reply,dict):
                data=reply
            else:
                value=str(reply or "").strip()
                if value.startswith("```") and value.endswith("```"):
                    value=value.split("\n",1)[1].rsplit("```",1)[0].strip()
                data=json.loads(value)
            plan=validate_plan(data,inventory,hops)
            return {"ok":True,"director_ref_preview":plan,"text":"Reference suggestion ready (metadata only; Native unchanged).","attempts":attempt+1,"warnings":[]}
        except (ValueError,TypeError,KeyError,IndexError) as exc:
            detail=str(exc)[:250] or type(exc).__name__
            errors.append("Attempt "+str(attempt+1)+": "+detail)
            feedback="\nPrevious output rejected: "+detail+". Return a complete corrected JSON object."
    return {"ok":False,"error":"Reference suggestion failed validation after 2 attempts. "+errors[-1],"errors":errors,"attempts":2,"warnings":[]}
