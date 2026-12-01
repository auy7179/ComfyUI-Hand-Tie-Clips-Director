"""Preview 2.4 tool registry regression (mock completion, no GPU/LLM)."""
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import director_recommend as d
import director_tool_registry as reg

count=0
def check(ok):
    global count
    assert ok
    count+=1

def selection(scope,*codes,mode="sequence",subjects=(),text=""):
    return dict(scope=scope,tools=list(codes),mode=mode,subjects=list(subjects),text=text,reason="Fits scene")

def reply(*rows):
    return json.dumps({"summary":"ทดสอบ 🎬","selections":rows},ensure_ascii=False)

candidates=[{"key":k,"category":c,"label":k} for k,c in [
    ("cam5","camera"),("cam1","camera"),("cam4","camera"),("blue","light"),
    ("noir","style"),("wardrobe1","wardrobe"),("combat1","combat"),("combat2","combat")]]
cats=list(d.AUTO_BASE)+["combat"]
pool={p["key"]:p["category"] for p in candidates if p["category"] in cats}
registry=reg.build_registry(candidates,cats,d.FIX,"horror")
scopes=["global","1","2","3"]
subjects=["jay","nont"]
def decode(row):
    return reg.decode(row,registry,scopes,subjects,pool,d.validate)

check("READ_07" not in registry)
check(reg.build_registry(candidates,cats,d.FIX,"sensual commercial")["READ_07"]["value"]=="Sensual")
check(not any(t["category"]=="wardrobe" for t in registry.values()))
check(all("key" not in t for t in reg.public_tools(registry)))
check(decode(selection("1","CAM_01","CAM_02","CAM_03"))["keys"]==["cam5","cam1","cam4"])
check(decode(selection("1","EXP_02"))["value"]=="Subtle")
check(decode(selection("1","READ_04"))["value"]=="Tense")
check(decode(selection("1","LIFE_04"))["value"]=="Alive")
check(decode(selection("1","LIGHT_CUSTOM",text="Cold side lighting"))["kind"]=="custom")
check(decode(selection("2","LIGHT_INHERIT"))["kind"]=="inherit")
check(decode(selection("global","LIGHT_AUTO"))["kind"]=="auto")
check(decode(selection("1","COMBAT_01","COMBAT_02",mode="split",subjects=subjects))["subjects"]==subjects)
for invalid in [selection("1","CAM_01","LIGHT_01"),selection("1","CAM_01","CAM_AUTO"),
                selection("1","EXP_02","EXP_03"),selection("1","READ_07"),
                selection("global","LIGHT_INHERIT"),selection("1","LIGHT_CUSTOM"),
                selection("1","COMBAT_01",mode="split",subjects=["ghost"]),
                selection("1","COMBAT_01","COMBAT_02",mode="split",subjects=["jay","jay"]),
                selection("9","CAM_01"),selection("1","CAM_01","CAM_01"),
                selection("1","CAM_01",text="not custom")]:
    try:
        decode(invalid)
    except ValueError:
        check(True)
    else:
        raise AssertionError(invalid)
check(reg.missing_coverage({("global","camera"):{}},scopes,True)=={("1","light"),("2","light"),("3","light")})
check(reg.missing_coverage({("global","camera"):{} ,("global","light"):{}},scopes,True,True)=={(s,c) for s in ("1","2","3") for c in ("camera","light")})
props=reg.schema_for(registry,scopes,subjects)["properties"]["selections"]["items"]["properties"]
check("category" not in props and "value" not in props and "CAM_01" in props["tools"]["items"]["enum"])

async def main():
    payload={"scope":"global","all":True,"full":True,"protocol":"tools-v1","creative_query":"horror",
             "policy":{"categories":["combat","wardrobe"],"inventory":[{"tag":"jay","gender":"male","language":"Thai"}]},
             "subjects":subjects,"candidates":candidates}
    async def run(responses,extra=None):
        calls=[]
        async def complete(messages,schema):
            calls.append((messages,schema))
            return responses[min(len(calls)-1,len(responses)-1)]
        out=await d.recommend("horror",complete_fn=complete,payload={**payload,**(extra or {})},thread=[],hops=3)
        return out,calls
    out,calls=await run([reply(selection("global","CAM_01"),selection("1","LIGHT_01"),
        selection("2","LIGHT_01","UNKNOWN"),selection("3","LIGHT_01"),selection("1","EXP_02")),
        reply(selection("2","LIGHT_01"),selection("global","CAM_02"))])
    check(out["ok"] and not out["director_partial"] and out["attempts"]==2)
    check(next(r for r in out["director_directions"] if r["category"]=="camera")["keys"]==["cam5"])
    tools=calls[1][1]["properties"]["selections"]["items"]["properties"]["tools"]["items"]["enum"]
    check(all(x.startswith("LIGHT_") for x in tools) and "LIGHT_01" in tools)
    check(calls[1][1]["properties"]["selections"]["items"]["properties"]["scope"]["enum"]==["2"])
    check('"required_pairs": [["2", "light"]]' in calls[1][0][-1]["content"])
    check(out["director_trace"][0]["protocol"]=="tools-v1")
    out,_=await run([reply(selection("global","CAM_01"),selection("1","LIGHT_01"),
          selection("2","LIGHT_01","UNKNOWN"),selection("3","LIGHT_01"))])
    check(out["ok"] and out["director_failed_pairs"]==[["2","light"]] and len(out["warnings"])==1)
    out,_=await run([reply(selection("2","LIGHT_01"),selection("1","CAM_01"))],{"retry_pairs":[["2","light"]]})
    check(out["ok"] and len(out["director_directions"])==1 and out["director_directions"][0]["scope"]=="2")
    check(not out["director_partial"] and out["attempts"]==1 and not out["warnings"])
    out,_=await run([reply(selection("global","CAM_01"),selection("global","LIGHT_01"))])
    check(out["ok"] and not out["director_partial"] and out["attempts"]==1)
    out,_=await run(["not JSON",reply(selection("global","CAM_01"),selection("global","LIGHT_01"))])
    check(out["ok"] and not out["director_partial"] and out["attempts"]==2)
    out,_=await run([reply(selection("global","CAM_01"),selection("global","LIGHT_01"),selection("1","UNKNOWN"))])
    check(out["ok"] and out["director_unmapped"]==1 and out["director_partial"])
    out,_=await run([reply(selection("global","CAM_01"),selection("global","LIGHT_01"))],{"beat_aware":True})
    check(out["ok"] and out["director_partial"] and len(out["director_failed_pairs"])==6)
    out,_=await run(["not JSON"])
    check(not out["ok"] and out["attempts"]==2)
    out,_=await run([reply(selection("1","CAM_01"))],{"retry_pairs":[["1","wardrobe"]]})
    check(not out["ok"])
asyncio.run(main())
print("PASS",count,"tool registry assertions")
