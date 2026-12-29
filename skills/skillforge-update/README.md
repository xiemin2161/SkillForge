# SkillForge 技能更新 1.0.3

[查看安装步骤](../../README.md#安装) · [打开完整模拟对话长图](tutorial.svg)

右侧灰色气泡是你在 Codex 对话中发送的内容，左侧是模拟回复。不同场景展示可选分支，按需要选用，无需逐条照发。图中项目、数据及操作结果仅作示例。

![SkillForge 技能更新操作示例，从发送口令到查看结果](tutorial.svg)

## 在 Codex 对话中更新

安装本技能并准备 Python 3.10+。在要更新的设备上打开 Codex 对话，按目的发送其中一句。

| 目的 | 发送内容 | 结果 |
| --- | --- | --- |
| 先看版本 | 仅检查 SkillForge 技能更新 | 列出版本差异，不安装 |
| 安装更新 | 更新 SkillForge 技能 | 从 GitHub 的 main 分支核对已安装的 SkillForge 技能，自动更新可安全更新的版本 |

**注意**，发送「检查 SkillForge 技能更新」也会自动安装更新。只想查看时，请保留「仅」字。看完版本后决定安装，在同一对话发送「更新 SkillForge 技能」。完成后核对更新结果和跳过原因。未安装的技能需另行安装。

## 可选的终端操作

以下四行分别用于只检查、更新全部已安装的 SkillForge 技能、只更新对话交接、回滚。按需选择一行在终端运行，示例假设技能目录为 `~/.codex/skills`。

```sh
python3 ~/.codex/skills/skillforge-update/scripts/update.py --skills-dir ~/.codex/skills check
python3 ~/.codex/skills/skillforge-update/scripts/update.py --skills-dir ~/.codex/skills update
python3 ~/.codex/skills/skillforge-update/scripts/update.py --skills-dir ~/.codex/skills update --skill conversation-handoff
python3 ~/.codex/skills/skillforge-update/scripts/update.py --skills-dir ~/.codex/skills rollback <备份ID>
```

回滚命令需将 `<备份ID>` 替换为实际 ID（不带尖括号）。更新器采用固定 GitHub 仓库和单次 commit 的文件清单，不需要 GitHub 凭据；需能访问 GitHub API 和 raw.githubusercontent.com。遇到 GitHub 暂时不可用或可恢复网络错误时，只读请求最多进行三次短暂退避重试。更新器与其他技能各自独立版本，完整版本和文件 SHA-256 指纹记录在仓库清单中。

任何自定义文件、缺失文件、无法验证来源的旧安装、链接或校验异常都会保留；已知无版本旧安装须命中完整旧发布指纹。安全的更新会在技能根目录同级的 `skillforge-backups` 内保留原件和恢复记录。更新只涉及当前根目录中的已安装技能。若备份 ID 或根目录不匹配，或更新后的安装已有改动，自动回滚会停止并保留内容。

如果更新中断，先检查同级备份目录及对应的 `record.json`、`original/`，保留所有原件。若目标技能目录已缺失，可核实对应 `original/` 后恢复其原位置。更新锁只应在确认进程已结束、状态已核对后移除。重新开始宿主会话可以核对新版本是否被加载。

本技能的完整执行要求见 [SKILL.md](SKILL.md)。

## 开发与参考来源

自行开发。使用 SkillForge 的版本清单与文件指纹识别可安全更新的安装项。
