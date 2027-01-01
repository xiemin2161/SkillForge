"""Static contract checks for conversational examples, not a live intent classifier."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
HEADER = ("发送口令", "发送位置", "能帮你完成什么", "自然语言触发示例")


def cells(line):
    return tuple(value.strip() for value in line.strip().strip("|").split("|"))


def command_tables(text):
    lines = text.splitlines()
    commands = set()
    rows = 0
    for i, line in enumerate(lines):
        if not line.startswith("|") or cells(line)[0] != HEADER[0]:
            continue
        if cells(line) != HEADER:
            raise ValueError("instruction table must contain four columns")
        if i + 1 >= len(lines) or cells(lines[i + 1]) != ("---",) * 4:
            raise ValueError("instruction table divider")
        j = i + 2
        while j < len(lines) and lines[j].startswith("|"):
            row = cells(lines[j])
            if len(row) != 4 or not all(row):
                raise ValueError("instruction row missing a column")
            if not ("Codex" in row[1] or "Dot 私聊" in row[1]):
                raise ValueError("instruction row missing concrete host conversation")
            samples = [v.strip().strip("「」").strip() for v in row[3].split("<br>")]
            if not 2 <= len(samples) <= 3 or not all(samples) or len(samples) != len(set(samples)):
                raise ValueError("instruction row needs two or three distinct natural language examples")
            commands.add(row[0])
            rows += 1
            j += 1
        if j == i + 2:
            raise ValueError("instruction table must not be empty")
    if not rows:
        raise ValueError("no instruction tables")
    return commands, rows


class NaturalLanguageDocsTests(unittest.TestCase):
    def test_each_skill_has_discoverable_routes_and_examples(self):
        skills = json.loads((ROOT / "manifest-v2.json").read_text())["skills"]
        routes = (ROOT / "tools/INSTALLATION.md").read_text()
        for name in skills:
            with self.subTest(skill=name):
                directory = ROOT / "skills" / name
                instructions = (directory / "SKILL.md").read_text()
                description = re.search(r"^description: (.+)$", instructions, re.M)
                self.assertIsNotNone(description)
                # Check that discovery describes an intent rather than requiring only a literal command.
                self.assertRegex(description[1], r"自然语言|明确要求|明确同等")
                self.assertIn("引用", instructions)
                self.assertIn("讨论", instructions)
                self.assertIn(name, routes)
                command_tables((directory / "README.md").read_text())
                reference = directory / "references/commands.md"
                if reference.is_file():
                    command_tables(reference.read_text())

    def test_legacy_shortcuts_and_safe_query_boundaries_remain_documented(self):
        legacy = {
            "agent-delegation-policy": ("修改子智能体调度", "开启Dot模式", "退出Dot模式", "查看Dot模式", "恢复Dot模式继承", "临时满配", "验证Dot模型"),
            "codex-config-optimize": ("优化配置", "仅审查 Codex 全局配置"),
            "codex-execution-guard": ("配置执行治理", "执行治理"),
            "conversation-handoff": ("恢复工作", "开始交接"),
            "dot-imagegen": ("开启Dot生图", "关闭Dot生图", "查看Dot生图状态", "恢复Dot生图继承", "配置Dot生图目录", "查看Dot生图目录", "恢复Dot生图默认目录"),
            "dot-project-manager": ("配置 Dot 开发", "添加设备", "查看 Dot 工作", "控制 Dot 工作", "检测 Dot 最高模型"),
            "dot-video": ("开启Dot视频", "关闭Dot视频", "查看Dot视频状态", "恢复Dot视频继承", "配置Dot视频目录", "查看Dot视频目录", "恢复Dot视频默认目录", "验证Dot视频模型"),
            "project-acceptance": ("配置项目验收", "项目验收"),
            "review-prevention": ("自动复盘",),
            "skillforge-update": ("检查 SkillForge 技能更新", "仅检查 SkillForge 技能更新", "更新 SkillForge 技能", "回滚 SkillForge 技能到指定备份"),
            "update-all-skills": ("更新技能", "更新skill", "仅检查本机全部技能"),
        }
        for name, shortcuts in legacy.items():
            readme = (ROOT / "skills" / ("mivuo-"+name) / "README.md").read_text()
            instructions = (ROOT / "skills" / ("mivuo-"+name) / "SKILL.md").read_text()
            for shortcut in shortcuts:
                with self.subTest(skill=name, shortcut=shortcut):
                    self.assertIn(shortcut, readme + instructions)
        update = (ROOT / "skills/mivuo-skillforge-update/SKILL.md").read_text()
        self.assertIn("只询问是否有新版", update)
        self.assertIn("用 check，不安装", update)
        self.assertIn("--skill", update)
        manager = (ROOT / "skills/mivuo-dot-project-manager/references/commands.md").read_text()
        self.assertIn("项目级 codex 覆盖", manager)
        self.assertIn("不新建或启动替代对话", manager)

    def test_reject_old_or_incomplete_example_tables(self):
        valid = "| " + " | ".join(HEADER) + " |\n| --- | --- | --- | --- |\n| 旧口令 | Codex 项目对话 | 查询 | 请查看实际状态<br>告诉我当前结果 |"
        self.assertEqual(command_tables(valid)[1], 1)
        for broken in (
            valid.replace("| 自然语言触发示例", ""),
            valid.replace("<br>告诉我当前结果", ""),
            valid.replace("告诉我当前结果", "请查看实际状态"),
            valid.replace("Codex 项目对话", "随便哪里"),
        ):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                command_tables(broken)


if __name__ == "__main__":
    unittest.main()
