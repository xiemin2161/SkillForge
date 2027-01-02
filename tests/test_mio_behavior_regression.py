"""Run original behavior cases against actual MIO packages as well. No live hosts."""
import types,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILES=("test_conversation_handoff.py","test_dot_codex_repair.py","test_dot_codex_repair_turn_window.py","test_dot_device_binding.py","test_dot_project_manager.py","test_dot_standalone.py","test_effective_mode.py","test_guard.py","test_registry.py","test_rules_audit.py","test_temporary.py","test_usage.py")
def load_tests(loader,tests,pattern):
    suite=unittest.TestSuite()
    for name in FILES:
        path=ROOT/"tests"/name
        mod=types.ModuleType("mio_actual_"+path.stem)
        mod.__file__=str(path)
        source=path.read_text().replace("mivuo-","mio-")
        if name=="test_dot_codex_repair_turn_window.py":
            source=source.replace("2.0.1","3.0.0")  # only the recorded published skill metadata assertion
        exec(compile(source,str(path),"exec"),mod.__dict__)
        suite.addTests(loader.loadTestsFromModule(mod))
    return suite
