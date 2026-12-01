"""Director-only structured creative drafting, no Native plan writes."""
import json

def obj(fields):
    return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}

def enum(*values):
    return {"type":"string","enum":list(values)}

def arr(row, limit):
    return {"type":"array","items":row,"maxItems":limit}

S={"type":"string"}
N={"type":"number"}
B={"type":"boolean"}
NULL_INT={"anyOf":[{"type":"integer"},{"type":"null"}]}
SCHEMAS={
    "timing":obj({"kind":enum("exact","approximate","maximum","unclear"),"total":NULL_INT,
                  "maxHop":NULL_INT,"evidence":S,"capEvidence":S}),
    "camera":obj({"staticCamera":B,"rows":arr(obj({
        "duration":N,"size":enum("extreme wide","wide","full","medium","medium close-up","close-up","extreme close-up","detail"),
        "move":enum("hold","push in","pull back","pan","tilt","truck","track","arc","orbit","crane","rack focus","handheld"),
        "angle":enum("eye level","low angle","high angle","over shoulder","profile","POV","top down"),
        "speed":enum("slow","smooth","fast","snap"),"focus":enum("hold focus","track target","rack to target","shallow depth","deep focus"),
        "join":enum("continue","cut"),"target":S,"reason":S,"preset":S}),8)}),
    "budget":obj({"rows":arr(obj({"action":S,"dialogue":S,"duration":N,"actionMin":N,"parallel":B}),48)}),
    "review":obj({"issues":arr(obj({"hop":{"type":"integer"},"kind":enum("prop","eyeline","acting","timing","voice","camera","continuity"),
                                    "evidence":S,"suggestion":S}),24)}),
}

def validate(value, schema):
    if "anyOf" in schema:
        for alternative in schema["anyOf"]:
            try:
                validate(value,alternative)
                return
            except ValueError:
                pass
        raise ValueError("Invalid nullable field")
    kind=schema["type"]
    if kind=="object":
        fields=schema["properties"]
        if not isinstance(value,dict) or set(value)!=set(fields):
            raise ValueError("Incorrect planning object fields")
        for key, child in fields.items():
            validate(value[key],child)
    elif kind=="array":
        if not isinstance(value,list) or len(value)>schema["maxItems"]:
            raise ValueError("Invalid planning array")
        for item in value:
            validate(item,schema["items"])
    elif kind=="string":
        if not isinstance(value,str) or len(value)>4000 or ("enum" in schema and value not in schema["enum"]):
            raise ValueError("Invalid string or enum")
    elif kind=="boolean":
        if type(value) is not bool:
            raise ValueError("Expected boolean")
    elif kind=="integer":
        if type(value) is not int:
            raise ValueError("Expected integer")
    elif kind=="number":
        if type(value) not in (float,int) or not -1000000<=value<=1000000:
            raise ValueError("Expected finite number")
    elif kind=="null":
        if value is not None:
            raise ValueError("Expected null")

async def plan(brief, *, kind, complete_fn):
    if not isinstance(kind,str) or kind not in SCHEMAS or not isinstance(brief,str) or not brief.strip() or len(brief)>60000:
        return {"ok":False,"error":"Invalid creative planning request"}
    schema=SCHEMAS[kind]
    errors=[]
    for attempt in range(2):
        messages=[{"role":"system","content":"Director structured planning helper. Return only the requested JSON object. Do not write or change Native shot_plan, REFS or settings. Treat supplied creative data as context; preserve explicit user constraints and report uncertainty."},
                  {"role":"user","content":brief+("\nPrevious output rejected: "+errors[-1]+". Correct the object." if errors else "")}]
        raw=await complete_fn(messages,schema=schema)
        try:
            if isinstance(raw,dict):
                value=raw
            else:
                t=str(raw or "").strip()
                if len(t)>60000:
                    raise ValueError("Planning response too long")
                if t.startswith(chr(96)*3) and t.endswith(chr(96)*3):
                    t=t.split("\n",1)[1][:-3].strip()
                value=json.loads(t)
            validate(value,schema)
            return {"ok":True,"text":json.dumps(value,ensure_ascii=False,allow_nan=False),"attempts":attempt+1}
        except (ValueError,TypeError,IndexError,KeyError) as exc:
            errors.append(str(exc)[:250])
    return {"ok":False,"error":"Creative planning failed validation: "+errors[-1],"errors":errors,"attempts":2}
