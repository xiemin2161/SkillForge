# SkillForge 技能更新

使用 Python 3.10 或以上版本，定期或按需从 SkillForge GitHub 仓库的 main 检查当前宿主已经安装的 SkillForge 技能。安装本目录后，在支持技能发现的宿主中明确点名本技能，或发送：

- 「检查 SkillForge 技能更新」或「更新 SkillForge 技能」：发现可安全更新的版本后自动安装。
- 「仅检查 SkillForge 技能更新」：只查看可用版本。

直接运行示例（假设实际技能目录为 `~/.codex/skills`）：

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
