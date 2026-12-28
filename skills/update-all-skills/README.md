# 本机全量技能更新

检查当前设备实际安装、启用及归档的技能，核对可信来源，并在授权范围内更新可安全更新的项目。完整流程与边界见 [SKILL.md](SKILL.md)。

## 安装与使用

Python 3.10 或更新版本用于清点。获取本仓库后，复制到宿主实际使用的技能目录，例如：

```sh
mkdir -p ~/.codex/skills
test ! -e ~/.codex/skills/update-all-skills && test ! -L ~/.codex/skills/update-all-skills && cp -R skills/update-all-skills ~/.codex/skills/
```

已有同名目录时先检查，以上命令不会覆盖。按宿主要求在新会话中确认技能已被发现；需要短口令自动触发时，参照[首页](../../README.md)配置生效的 `AGENTS.md`。

单独发送「更新技能」或「更新skill」授权检查并安全更新；英文大小写不敏感。明确要求「仅检查本机全部技能」则只读，不修改技能、锁文件、管理器状态或配置。「检查 SkillForge 技能更新」和「更新 SkillForge 技能」走 `skillforge-update` 专用入口。单技能任务和讨论、引用口令不会启动全量更新。

清点脚本只发现入口，不下载或更新：

```sh
python3 ~/.codex/skills/update-all-skills/scripts/inventory.py --root active=/实际技能目录 > /私有工作目录/inventory.json
```

脚本也扫描默认候选根；输出含本机路径，应保存在权限受限的私有目录。软链子树不自动递归，按实际宿主配置补充扫描。系统技能、插件缓存和管理器托管资源仅由其支持的技能级机制管理；来源不明、存在定制冲突或权限不足的条目保留。更新依赖宿主提供文件、网络、来源验证与必要的独立验收能力；缺失能力时应报告，不能声称完成验收。

## 版本更新

此技能独立使用 `metadata.version`。已安装 SkillForge 更新器时，可通过该更新器检查并安全更新已识别的发布版本；来源与备份规则见 [SkillForge 更新说明](../skillforge-update/README.md)。自定义版本或未知来源不会被强制覆盖。
