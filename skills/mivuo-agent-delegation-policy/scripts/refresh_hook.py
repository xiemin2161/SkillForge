"""Reintroduce the live dispatch rule on each supported host lifecycle event."""
import json
import sys

EVENTS = {"UserPromptSubmit", "SessionStart", "PreToolUse"}
RULE = (
    "当前任务调度前置检查：读取 mivuo-agent-delegation-policy 最新 SKILL.md。"
    "每次开始实施、安排子任务、复用执行者、派发或返工前，"
    "必须按宿主实际项目根运行 scripts/effective_mode.py --project 项目绝对路径；"
    "明确无项目用 --no-project。不能复用先前轮次的结果。"
    "mode=dot 时用技能内置 Dot 本机流程实际提交并取回结果，"
    "主对话负责协调与验收；已经在途的工作按原批号收尾，避免重投。"
    "服从用户本次明确指令、宿主权限及更高优先级规则。"
    "查询失败或范围不明时先核实，勿以旧模式代替。"
)


def message(event):
    if event not in EVENTS:
        return {}
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": RULE}}


if __name__ == "__main__":
    try:
        payload = json.load(sys.stdin)
        print(json.dumps(message(payload.get("hook_event_name")), ensure_ascii=False))
    except (ValueError, AttributeError):
        print("{}")
