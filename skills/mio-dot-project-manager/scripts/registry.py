"""Validate and preview a Dot project registry; never dispatch or mutate."""
import argparse
import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath

MODES = ("native", "codex", "off")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def string(value, label):
    require(isinstance(value, str) and value.strip() == value and bool(value), label)
    return value

def unique(rows, label):
    require(isinstance(rows, list), label)
    result = {}
    for row in rows:
        require(isinstance(row, dict), label)
        key = string(row.get("id"), label)
        require(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key) and key not in result, label)
        result[key] = row
    return result

def root_key(value):
    value = string(value, "root")
    windows = bool(re.match(r"^[A-Za-z]:[\\/]", value)) or value.startswith("\\\\")
    path = PureWindowsPath(value) if windows else PurePosixPath(value)
    require(path.is_absolute() and ".." not in path.parts and len(path.parts) > 1, "absolute project root required")
    return str(path).casefold() if windows else str(path)

def validate(state):
    require(isinstance(state, dict) and type(state.get("schema")) is int and state["schema"] == 1, "schema")
    require(type(state.get("enabled")) is bool, "enabled")
    devices = unique(state.get("devices"), "duplicate or invalid device ID")
    projects = unique(state.get("projects"), "duplicate or invalid project ID")
    envs, roots = set(), set()
    for device in devices.values():
        for key in ("name", "hostname", "environment_id"):
            string(device.get(key), key)
        env = device["environment_id"]
        require(env not in envs, "duplicate environment")
        envs.add(env)
        require(device.get("default_mode") in MODES, "device mode")
        approved = device.get("approved_projects")
        require(isinstance(approved, list) and all(isinstance(p, str) for p in approved) and len(approved) == len(set(approved)), "approval list")
        require(all(p in projects and projects[p].get("device_id") == device["id"] for p in approved), "foreign approved project")
    for project in projects.values():
        string(project.get("name"), "project name")
        dev = project.get("device_id")
        require(isinstance(dev, str) and dev in devices, "unknown project device")
        key = (dev, root_key(project.get("root")))
        require(key not in roots, "duplicate project root")
        roots.add(key)
        require("mode" in project and project["mode"] in (*MODES, None), "project mode")
        require(type(project.get("paused")) is bool and type(project.get("pending")) is bool, "project pause/pending")
    return devices, projects

def effective(state):
    devices, projects = validate(state)
    result = {}
    for key, p in projects.items():
        d = devices[p["device_id"]]
        if not state["enabled"] or p["paused"]:
            mode = "paused"
        elif p["pending"]:
            mode = "pending"
        elif p["mode"] is not None:
            mode = p["mode"]
        elif key in d["approved_projects"]:
            mode = d["default_mode"]
        else:
            mode = "off"
        result[key] = mode
    return result

def plan(state, *, device=None, project=None, mode):
    require(mode in MODES and (device is None) != (project is None), "exactly one scope required")
    devices, projects = validate(state)
    if device is not None:
        require(device in devices, "unknown device")
        keys = [key for key,p in projects.items() if p["device_id"] == device]
    else:
        require(project in projects, "unknown project")
        keys = [project]
    current = effective(state)
    return [{"id":key, "mode_before":current[key], "requested":mode,
             "override_preserved":device is not None and projects[key]["mode"] is not None,
             "requires_confirmation":True,
             "pending_handoff":projects[key]["pending"]} for key in keys]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "effective", "plan"))
    parser.add_argument("file", type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--device")
    scope.add_argument("--project")
    parser.add_argument("--mode", choices=MODES)
    a = parser.parse_args()
    try:
        state = json.loads(a.file.read_text(encoding="utf-8"))
        if a.action == "plan":
            result = plan(state, device=a.device, project=a.project, mode=a.mode)
        else:
            require(a.device is None and a.project is None and a.mode is None, "scope only valid for plan")
            validate(state)
            result = {"valid":True} if a.action == "validate" else effective(state)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"invalid registry: {exc}\n")

if __name__ == "__main__":
    raise SystemExit(main())
