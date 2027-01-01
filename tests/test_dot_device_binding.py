from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("agent-delegation-policy", "dot-imagegen", "dot-video")


class DeviceBindingTests(unittest.TestCase):
    def test_standalone_implementations_and_isolation(self):
        for name in NAMES:
            with self.subTest(skill=name), tempfile.TemporaryDirectory() as directory:
                funcs = runpy.run_path(str(ROOT / "skills" / ("mivuo-"+name) / "scripts/device_binding.py"))
                root = Path(directory)
                studio = {"computer_name": "Studio", "local_hostname": "studio"}
                mini = {"computer_name": "Mini", "local_hostname": "mini"}
                a = funcs["prepare"](root, studio)
                b = funcs["prepare"](root, mini)
                self.assertNotEqual(a["batch"], b["batch"])
                self.assertNotEqual(a["sha256"], b["sha256"])
                receipt_a = dict(a, thread_id="studio-thread", environment_id="studio-env")
                receipt_b = dict(b, thread_id="mini-thread", environment_id="mini-env")
                funcs["validate"](root, a["batch"], receipt_a, studio, bind=True)
                funcs["validate"](root, b["batch"], receipt_b, mini, bind=True)
                funcs["validate"](root, a["batch"], receipt_a, studio, bind=False)
                funcs["validate"](root, b["batch"], receipt_b, mini, bind=False)
                for bad in (receipt_b, dict(receipt_a, sha256=b["sha256"]),
                            dict(receipt_a, environment_id="mini-env"),
                            dict(receipt_a, thread_id="mini-thread"),
                            dict(receipt_a, computer_name="Mini")):
                    with self.assertRaises(ValueError):
                        funcs["validate"](root, a["batch"], bad, studio, bind=False)
                with self.assertRaises(ValueError):
                    funcs["validate"](root, a["batch"], receipt_a, mini, bind=False)
                c = funcs["prepare"](root, studio)
                with self.assertRaises(ValueError):
                    funcs["validate"](root, c["batch"],
                                      dict(c, thread_id="studio-thread", environment_id="studio-env"),
                                      studio, bind=True)
                funcs["validate"](root, a["batch"], receipt_a, studio, bind=False)
