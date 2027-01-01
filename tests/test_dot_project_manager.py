import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/mivuo-dot-project-manager/scripts/registry.py"
spec = importlib.util.spec_from_file_location("dot_manager_registry", SCRIPT)
registry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry)

def fixture():
    return {
        "schema": 1, "enabled": True,
        "devices": [
            {"id":"a","name":"Example A","hostname":"a","environment_id":"env-a","default_mode":"native","approved_projects":["p","q"]},
            {"id":"b","name":"Example B","hostname":"b","environment_id":"env-b","default_mode":"codex","approved_projects":["s"]},
        ],
        "projects":[
            {"id":"p","name":"Work","device_id":"a","root":"/example/p","mode":None,"paused":False,"pending":False},
            {"id":"q","name":"Work","device_id":"a","root":"/example/q","mode":"codex","paused":False,"pending":False},
            {"id":"r","name":"New","device_id":"a","root":"/example/r","mode":None,"paused":False,"pending":False},
            {"id":"s","name":"Work","device_id":"b","root":"/example/p","mode":None,"paused":False,"pending":False},
        ]
    }

class DotManagerTests(unittest.TestCase):
    def test_modes_and_no_implicit_inheritance(self):
        self.assertEqual(registry.effective(fixture()), {"p":"native","q":"codex","r":"off","s":"codex"})
    def test_pause_and_pending(self):
        s=fixture(); s["projects"][0]["pending"]=True; s["projects"][1]["paused"]=True
        self.assertEqual(registry.effective(s), {"p":"pending","q":"paused","r":"off","s":"codex"})
        s["enabled"]=False
        self.assertEqual(set(registry.effective(s).values()), {"paused"})
    def test_explicit_off_and_batch_scope(self):
        s=fixture(); s["projects"][0]["mode"]="off"; before=copy.deepcopy(s)
        self.assertEqual(registry.effective(s)["p"],"off")
        plan=registry.plan(s,device="a",mode="native")
        self.assertEqual([p["id"] for p in plan],["p","q","r"])
        self.assertEqual([p["override_preserved"] for p in plan],[True,True,False])
        self.assertTrue(all(p["requires_confirmation"] for p in plan))
        self.assertEqual(s,before)
        self.assertEqual([p["id"] for p in registry.plan(s,project="s",mode="native")],["s"])
    def test_invalid_registry(self):
        cases=[]
        s=fixture();s["devices"][1]["environment_id"]="env-a";cases.append(s)
        s=fixture();s["devices"][1]["approved_projects"]=["p"];cases.append(s)
        s=fixture();s["projects"][1]["id"]="p";cases.append(s)
        s=fixture();s["projects"][1]["root"]="/example/p";cases.append(s)
        s=fixture();s["projects"][1]["root"]="/example/../p";cases.append(s)
        s=fixture();s["projects"][1]["device_id"]="missing";cases.append(s)
        s=fixture();s["projects"][1]["mode"]="unknown";cases.append(s)
        s=fixture();s["projects"][1]["paused"]=1;cases.append(s)
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError): registry.validate(case)
    def test_cli_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"registry.json"; p.write_text(json.dumps(fixture()))
            original=p.read_bytes()
            result=subprocess.run([sys.executable,"-B",str(SCRIPT),"plan",str(p),"--device","b","--mode","native"],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)[0]["id"],"s")
            self.assertEqual(p.read_bytes(),original)

if __name__ == "__main__":
    unittest.main()
