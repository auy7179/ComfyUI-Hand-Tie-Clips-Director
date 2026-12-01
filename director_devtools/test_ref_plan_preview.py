"""Offline Preview 3.0.1 reference planner tests."""
import importlib.util, pathlib, unittest, asyncio, json
spec=importlib.util.spec_from_file_location("director_ref_intelligence",pathlib.Path(__file__).resolve().parents[1]/"director_ref_intelligence.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
class RefTests(unittest.TestCase):
    def setUp(self):
        self.register=[{"tag":"jay","file":"face","subject":1,"voice":"v.wav","source":"refmod"},{"tag":"coat","file":"coat.png","subject":1},{"tag":"boot","file":""}]
        self.meta=[{"tag":"jay","type":"identity"},{"tag":"coat","type":"wardrobe"},{"tag":"boot","type":"product"}]
        self.inv=m.inventory_for(self.register,self.meta)
        self.row={"hop":1,"sceneId":"street","joinIntent":"start","subjectsPresent":["jay"],"subjectsAbsent":[],"subjectsUnknown":[],"visualTags":["jay","coat"],"voiceIntent":"silent","faceReentry":False,"reason":"identity"}
    def plan(self,**overrides):
        return {"hops":[{**self.row,**overrides}],"missingAssets":["dedicated boot plate"]}
    def test_valid(self):
        self.assertEqual(m.validate_plan(self.plan(),self.inv,1),self.plan())
    def test_invented(self):
        with self.assertRaises(ValueError): m.validate_plan(self.plan(visualTags=["fake"]),self.inv,1)
    def test_unconfigured(self):
        with self.assertRaises(ValueError): m.validate_plan(self.plan(visualTags=["boot"]),self.inv,1)
    def test_duplicate(self):
        with self.assertRaises(ValueError): m.validate_plan(self.plan(visualTags=["jay","jay"]),self.inv,1)
    def test_absent(self):
        with self.assertRaises(ValueError): m.validate_plan(self.plan(subjectsPresent=[],subjectsAbsent=["jay"]),self.inv,1)
    def test_unknown_presence(self):
        self.assertEqual(m.validate_plan(self.plan(subjectsPresent=[],subjectsUnknown=["jay"]),self.inv,1)["hops"][0]["subjectsUnknown"],["jay"])
    def test_retry(self):
        calls=[]
        async def complete(messages,schema=None):
            calls.append(messages)
            return "bad" if len(calls)==1 else json.dumps(self.plan())
        result=asyncio.run(m.suggest("test",complete_fn=complete,register=self.register,metadata=self.meta,hops=1))
        self.assertTrue(result["ok"])
        self.assertEqual(result["attempts"],2)
    def test_diagnostic(self):
        async def complete(messages,schema=None):
            return json.dumps(self.plan(subjectsPresent=[],subjectsAbsent=[]))
        result=asyncio.run(m.suggest("test",complete_fn=complete,register=self.register,metadata=self.meta,hops=1))
        self.assertFalse(result["ok"])
        self.assertEqual(result["attempts"],2)
        self.assertIn("Hop 1",result["error"])
        self.assertEqual(len(result["errors"]),2)
    def test_subject_consistency(self):
        inv=self.inv+[{"tag":"body","subject":1,"type":"identity","configured":True}]
        with self.assertRaises(ValueError): m.validate_plan(self.plan(subjectsAbsent=["body"]),inv,1)
        self.assertEqual(m.validate_plan(self.plan(subjectsPresent=["jay","body"]),inv,1)["hops"][0]["visualTags"],["jay","coat"])
    def test_incomplete_inventory(self):
        with self.assertRaises(ValueError): m.inventory_for(self.register,self.meta[:1])
    def test_bad_inventory(self):
        with self.assertRaises(ValueError): m.inventory_for(self.register,[{"tag":"fake"}])
if __name__=="__main__": unittest.main()
