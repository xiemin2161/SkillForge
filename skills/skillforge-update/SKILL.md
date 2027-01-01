---
name: skillforge-update
description: 用户要求「检查 SkillForge 技能更新」或「更新 SkillForge 技能」时，从 SkillForge 官方 GitHub 仓库核对并自动更新当前宿主已安装的发布技能。亦支持明确要求仅查看更新和回滚指定备份。
metadata:
  version: "1.0.4"
  repository: "https://github.com/xiemin2161/SkillForge"
  update-skill: "skillforge-update"
---

# 检查并更新 SkillForge 技能

「检查 SkillForge 技能更新」「更新 SkillForge 技能」及表达相同意图的明确请求授权本次检查与安装可安全更新的已安装 SkillForge 技能。明确只要求检查可用版本时，保持只读。仅讨论、引用或修改本技能说明时不触发更新。

1. 核实当前宿主实际使用并授权管理的技能根目录，以及本技能实际所在目录。按宿主配置确认位置，例如 `$CODEX_HOME/skills`、`~/.codex/skills` 或其他原生技能注册目录。若当前环境同时使用多个根目录，分别确定授权范围，仅在各自的真实目录执行。使用当前技能目录内的 `scripts/update.py` 和本机 Python 3.10 以上的解释器。
2. 运行 `python3 /实际路径/skillforge-update/scripts/update.py --skills-dir /实际技能根目录 update`。明确要求只查看时将 `update` 换为 `check`。指定单个技能时追加 `--skill 技能名`，支持重复指定。
3. 更新器固定通过 `xiemin2161/SkillForge` 的 GitHub main 获取真实 commit，并从该 commit 读取版本清单与文件内容。每个技能独立比较稳定语义版本号。只有本机全目录校验与上游记录吻合、远端版本更新时才下载校验并替换。已知的无版本安装由完整文件指纹识别。遇到本机自定义、未知来源、软链接、校验失败或较新本机版本时保留原件。仅处理清单中已实际安装的技能目录，不安装新增技能，不启用归档、系统或插件能力。
4. 更新器在技能根目录的同级 `skillforge-backups` 中准备暂存内容和原件备份，逐个技能核验、替换并确认结果。遇到某项更新失败时继续检查其他技能。用户明确要求恢复某次备份时运行 `python3 /实际路径/skillforge-update/scripts/update.py --skills-dir /实际技能根目录 rollback 备份ID`。应先核对技能根目录及备份 ID；回滚也会保留回滚前的原件。不得自行清除备份、修改全局 AGENTS.md 或同步其他设备。异常退出留下锁或备份时，先核实实际状态；确认更新进程已经结束、原件已恢复或备份可恢复后，才清除本次遗留的空锁目录。
5. 汇报实际来源 commit、各技能安装前后的版本、备份 ID、异常及保留原因。若宿主能验证新会话注册，核对更新后的技能可读取且依赖完整；当前运行会话仍可能持有旧技能快照。只读 GitHub GET 遇到 HTTP 429、502、503、504 或可恢复的网络异常时进行最多三次短暂退避重试；重试耗尽或网络失败时说明本次无法取得最新版本，不把本机版本当成远端最新版。无需更新时明确说明。
