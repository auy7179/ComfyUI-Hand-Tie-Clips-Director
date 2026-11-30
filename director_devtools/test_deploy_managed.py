"""Offline tests of deploy's managed-overlay drift checks (temporary Git repo)."""
import importlib.util, pathlib, tempfile, unittest, subprocess, json
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("deploy",pathlib.Path(__file__).with_name("deploy.py"))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class DeployTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.repo=pathlib.Path(self.tmp.name)/"repo"; self.repo.mkdir()
        self.target=pathlib.Path(self.tmp.name)/"ComfyUI"/"custom_nodes"/"target"; self.target.mkdir(parents=True)
        self.git("init","-q"); self.git("config","user.email","test@example.invalid"); self.git("config","user.name","Test")
        self.put("native.py","base"); self.base=self.commit("base")
        self.put("js/overlay.js","old"); self.put("js/stable.js","stable\n"); self.put("js/settings.json","private")
        self.old=self.commit("old")
        self.put("js/overlay.js","new"); self.new=self.commit("new")
        self.patch=patch.object(m,"BASE",self.base); self.patch.start(); self.addCleanup(self.patch.stop)
        for name,value in [("js/overlay.js","old"),("js/stable.js","stable\n"),("js/settings.json","local private")]:
            m.write(self.target/name,value.encode())
    def git(self,*args): return subprocess.check_output(["git","-C",str(self.repo),*args]).decode().strip()
    def put(self,name,value): m.write(self.repo/name,value.encode())
    def commit(self,msg): self.git("add","."); self.git("commit","-qm",msg); return self.git("rev-parse","HEAD")
    def test_unchanged_managed_checked(self):
        checked,changes,skipped=m.inspect_managed(self.repo,self.target,self.old,self.new)
        self.assertIn("js/stable.js",checked); self.assertNotIn("js/stable.js",changes)
        self.assertEqual(changes["js/overlay.js"],(b"old",b"new"))
        self.assertIn("js/settings.json",skipped); self.assertNotIn("native.py",checked)
    def test_drift_unchanged_blocks(self):
        m.write(self.target/"js/stable.js",b"modified")
        with self.assertRaisesRegex(ValueError,"Local drift.*stable"):m.inspect_managed(self.repo,self.target,self.old,self.new)
    def test_noop_still_checks(self):
        m.write(self.target/"js/stable.js",b"modified")
        with self.assertRaises(ValueError):m.inspect_managed(self.repo,self.target,self.old,self.old)
    def test_line_endings(self):
        m.write(self.target/"js/stable.js",b"stable\r\n")
        checked,changes,_=m.inspect_managed(self.repo,self.target,self.old,self.old)
        self.assertEqual(changes,{})
    def test_deploy_rollback_roundtrip(self):
        self.git("update-ref","refs/remotes/origin/director-preview3-adaptive-timeline",self.new)
        previous=json.dumps({"commit":self.old}).encode()
        m.write(self.target/m.STATE,previous)
        with patch("builtins.input",return_value="DEPLOY"):
            m.deploy(self.repo,self.target,"director-preview3-adaptive-timeline",True)
        self.assertEqual(m.read(self.target/"js/overlay.js"),b"new")
        self.assertEqual(m.read(self.target/"js/settings.json"),b"local private")
        with patch("builtins.input",return_value="ROLLBACK"):
            m.rollback(self.target)
        self.assertEqual(m.read(self.target/"js/overlay.js"),b"old")
        self.assertEqual(m.read(self.target/m.STATE),previous)
if __name__=="__main__":unittest.main()
