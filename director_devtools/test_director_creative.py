"""Offline structured creative schema tests."""
import asyncio
import importlib.util
import json
import pathlib
import unittest
spec=importlib.util.spec_from_file_location("director_creative",pathlib.Path(__file__).resolve().parents[1]/"director_creative.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
class CreativeTests(unittest.TestCase):
    def run_plan(self,kind,answers):
        calls=[]
        async def complete(messages,schema=None):
            calls.append((messages,schema))
            return answers[min(len(calls)-1,len(answers)-1)]
        return asyncio.run(m.plan("test",kind=kind,complete_fn=complete)),calls
    def test_retry(self):
        valid={"kind":"exact","total":20,"maxHop":12,"evidence":"20 วิ","capEvidence":"12 วิ"}
        out,calls=self.run_plan("timing",["invalid",json.dumps(valid)])
        self.assertTrue(out["ok"])
        self.assertEqual(out["attempts"],2)
        self.assertEqual(json.loads(out["text"]),valid)
        self.assertEqual(calls[0][1],m.SCHEMAS["timing"])
    def test_invalid_fields(self):
        out,calls=self.run_plan("review",[{"issues":[{"hop":True,"kind":"prop","evidence":"x","suggestion":"y"}]}])
        self.assertFalse(out["ok"])
        self.assertEqual(len(calls),2)
    def test_empty_review(self):
        self.assertTrue(self.run_plan("review",[{"issues":[]}])[0]["ok"])
    def test_camera_enum(self):
        self.assertFalse(self.run_plan("camera",[{"staticCamera":False,"rows":[{"duration":1}]}])[0]["ok"])
    def test_unknown_kind(self):
        out,calls=self.run_plan("unknown",[{}])
        self.assertFalse(out["ok"])
        self.assertEqual(calls,[])
if __name__=="__main__": unittest.main()
