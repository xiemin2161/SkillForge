# SkillForge（技能工坊）

这里收集可供分享和复用的 Codex 技能。每个技能的 `SKILL.md` 是执行说明；使用前请阅读全文，并根据自己的环境、权限和需求审查。

## 技能目录

| 技能 | 用途 | 触发方式 |
| --- | --- | --- |
| [Codex 配置优化](skills/codex-config-optimize/README.md) | 检查并小幅优化本机 Codex 全局配置，保留能力和可恢复性 | 单独发送「优化配置」，或明确要求审查/优化 Codex 全局配置 |
| [对话交接](skills/conversation-handoff/README.md) | 将未完成工作交给同项目、同目录的新对话并核验 | 单独发送「开始交接」 |

## 安装

将需要的技能目录复制到当前 Codex 环境实际使用的技能目录。例如，若环境使用 `~/.codex/skills`：

```sh
mkdir -p ~/.codex/skills
test ! -e ~/.codex/skills/codex-config-optimize && test ! -L ~/.codex/skills/codex-config-optimize && cp -R skills/codex-config-optimize ~/.codex/skills/
test ! -e ~/.codex/skills/conversation-handoff && test ! -L ~/.codex/skills/conversation-handoff && cp -R skills/conversation-handoff ~/.codex/skills/
```

复制前检查目标是否已有同名目录，以免覆盖已有文件。技能目录位置和发现方式取决于宿主与配置；按实际环境调整，并在新会话中确认技能已被发现。若希望简短口令自动触发，还需在生效的全局或项目 `AGENTS.md` 中配置相应路由，例如：

```markdown
当用户单独发送「优化配置」时，使用 codex-config-optimize 技能。
当用户单独发送「开始交接」时，使用 conversation-handoff 技能。
```

也可以在支持技能调用的宿主中明确点名技能。讨论、引用或编辑触发词不应被当成交接指令。

## 安全与兼容性

- 技能不会替代当前平台规则和用户授权。检查操作范围，保护凭据、私有历史和配置；配置优化会按技能要求创建本地备份并验证恢复。
- 配置优化依赖实际环境的配置入口、可用工具和验证能力；具体路径及本地能力库脚本只是可选示例，不假设每台机器存在。
- 对话交接需要宿主提供可用的对话创建、读取、标题修改等能力；目标模式还需相应目标工具。普通聊天环境可能无法执行完整交接，应按技能说明报告缺口。
- 交接要求核实并保持旧主对话的完整模型 ID，不能确认或不支持时停止。创建时尝试使用 `thinking: "low"`；原模型不支持时省略该参数，不更换模型。实际接口和可用参数以宿主为准。
- 发布或分享技能前，应检查是否包含私人数据、凭据、内部路径，以及是否拥有分享相关内容的权利。

本仓库尚未选择或声明开源许可证；使用和再分发权限请向权利人确认。
