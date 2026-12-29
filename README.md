# SkillForge（技能工坊）

按你希望 AI 完成工作的方式选择入口。安装技能、设置定时任务和复制一次性提示词分别使用不同的目录。

| 分类 | 适合什么需求 | 怎么开始 |
| --- | --- | --- |
| [Skills · 技能库](#技能目录) | 在 Codex 中重复使用一套操作流程 | [安装所需技能](#安装)，再发送对应口令 |
| [Automations · 自动化任务库](automations/README.md) | 让应用按指定时间重复执行 | 复制完整模板到目标应用，发送后核对任务状态 |
| [Prompts · 提示词库](prompts/README.md) | 单次对话直接使用 | 无需安装，首批独立提示词待收录 |

## Automations · 自动化任务库

| 模板 | 版本 | 在哪里用 | 快捷入口 | 开发与参考来源 |
| --- | --- | --- | --- | --- |
| [Codex 额度重置监控](automations/codex-reset-monitor/README.md) | 1.0.0 | Dot · 北京时间每天 09:00 至 23:00，每 2 小时一次 | [完整提示词](automations/codex-reset-monitor/PROMPT.md) · [看图](automations/codex-reset-monitor/tutorial.svg) | 自行开发（基于维护者提供的 Dot 任务） |

打开[完整提示词](automations/codex-reset-monitor/PROMPT.md)，复制代码块全文到 Dot 对话中发送。模板会要求每轮汇总一次官方动态和第三方预测，不查询个人账户。仅浏览仓库不会创建任务。

## Prompts · 提示词库

| 提示词 | 版本 | 适用场景 | 快捷入口 | 开发与参考来源 |
| --- | --- | --- | --- | --- |
| 暂无独立条目 | — | — | — | — |

[查看一次性提示词目录](prompts/README.md)。这里预留给直接复制到对话中使用的独立提示词。

## 技能目录

首次使用请先按下方步骤安装。安装后，在 Codex 对话输入框发送下表中的一句话，不要输入引号或括号。点击技能名称可查看分步示例。

只查一个项目时，在该项目对话中发送「执行治理」。查全部已登记项目时，在不属于任何项目的对话中发送「执行治理」。

| 技能 | 版本 | 用途 | 在 Codex 对话中发送 | 开发与参考来源 |
| --- | --- | --- | --- | --- |
| [项目专属验收](skills/project-acceptance/README.md) · [看图](skills/project-acceptance/tutorial.svg) | 1.0.0 | 生成项目清单，实测成功和失败路径 | 在项目中发送「配置项目验收」或「项目验收」 | 参考 @poteto · [/create-verification-skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) |
| [自动复盘与防错](skills/review-prevention/README.md) · [看图](skills/review-prevention/tutorial.svg) | 1.0.0 | 去重独立事件，按证据建议回归测试 | 在项目中发送「自动复盘」 | 参考 @poteto · [/reflect](https://github.com/cursor/plugins/blob/main/pstack/skills/reflect/SKILL.md) 和 @poteto · [/correct](https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md) |
| [执行治理](skills/codex-execution-guard/README.md) · [看图](skills/codex-execution-guard/tutorial.svg) | 1.4.0 | 项目内仅查当前项目，无项目时查全部登记项目，按报告多选处理，支持大日志定位 | 换档发送「配置执行治理」，检查发送「执行治理」 | 参考 AI樟榆树的[执行治理提示词（视频）](https://www.bilibili.com/video/BV1jb1fztELr/) |
| [子智能体调度管理](skills/agent-delegation-policy/README.md) · [看图](skills/agent-delegation-policy/tutorial.svg) | 1.6.0 | 高风险主动质疑，按需派发或全量委派，支持配置组、自定义档位、精简任务说明及重要任务独立验收 | 单独发送「修改子智能体调度」 | 调度与分档自行开发。高风险质疑参考 @poteto · [/interrogate](https://github.com/cursor/plugins/blob/main/pstack/skills/interrogate/SKILL.md) |
| [Codex 配置优化](skills/codex-config-optimize/README.md) · [看图](skills/codex-config-optimize/tutorial.svg) | 1.3.0 | 按需加载专业角色和嵌套技能，审计规则、备份、实测输入及按时段分析用量 | 单独发送「优化配置」，只读发送「仅审查 Codex 全局配置，不做修改」 | 参考 AI樟榆树的[配置优化提示词（视频）](https://www.bilibili.com/video/BV193UYz9Ey3/)及 @poteto · [/no-prose](https://github.com/cursor/plugins/blob/main/pstack/skills/no-prose/SKILL.md) |
| [对话交接](skills/conversation-handoff/README.md) · [看图](skills/conversation-handoff/tutorial.svg) | 1.2.0 | 只读恢复进度，按需评估长会话，收到口令后将未完成工作交给同项目、同目录的新对话并核验 | 查看发送「恢复工作」，交接发送「开始交接」 | 交接流程自行开发。恢复工作参考 @poteto · [/ketchup](https://github.com/cursor/plugins/blob/main/pstack/skills/ketchup/SKILL.md) |
| [本机全量技能更新](skills/update-all-skills/README.md) · [看图](skills/update-all-skills/tutorial.svg) | 1.0.2 | 检查本机已安装和归档技能，并安全更新可信来源 | 只查发送「仅检查本机全部技能」，安装更新发送「更新技能」 | 自行开发 |
| [SkillForge 技能更新](skills/skillforge-update/README.md) · [看图](skills/skillforge-update/tutorial.svg) | 1.0.2 | 检查 GitHub 并自动更新已安装的 SkillForge 技能 | 只查发送「仅检查 SkillForge 技能更新」，安装更新发送「更新 SkillForge 技能」 | 自行开发 |

表中 @poteto 的原技能来自 [pstack](https://github.com/cursor/plugins/blob/main/pstack/README.md)，点击技能名可查看原始 SKILL.md。视频链接指向启发对应功能的提示词分享。

各技能独立使用稳定语义版本号（MAJOR.MINOR.PATCH）。每个发布目录的版本以其 SKILL.md 的 `metadata.version` 为准，完整文件 SHA-256 指纹和历史版本见 [版本清单](manifest.json)。

## 安装

以下是 macOS / Linux 终端命令。先在终端运行下面两行，下载仓库并进入目录。已有仓库时直接进入仓库根目录。

```sh
git clone https://github.com/xiemin2161/SkillForge.git
cd SkillForge
```

如果技能目录为 `~/.codex/skills`，先运行下面的第一行，再运行所需技能对应的一行。比如只安装执行治理，就运行前两行。整段运行会尝试安装八个技能并跳过已有同名目录。

```sh
mkdir -p ~/.codex/skills
test ! -e ~/.codex/skills/codex-execution-guard && test ! -L ~/.codex/skills/codex-execution-guard && cp -R skills/codex-execution-guard ~/.codex/skills/
test ! -e ~/.codex/skills/project-acceptance && test ! -L ~/.codex/skills/project-acceptance && cp -R skills/project-acceptance ~/.codex/skills/
test ! -e ~/.codex/skills/review-prevention && test ! -L ~/.codex/skills/review-prevention && cp -R skills/review-prevention ~/.codex/skills/
test ! -e ~/.codex/skills/agent-delegation-policy && test ! -L ~/.codex/skills/agent-delegation-policy && cp -R skills/agent-delegation-policy ~/.codex/skills/
test ! -e ~/.codex/skills/codex-config-optimize && test ! -L ~/.codex/skills/codex-config-optimize && cp -R skills/codex-config-optimize ~/.codex/skills/
test ! -e ~/.codex/skills/conversation-handoff && test ! -L ~/.codex/skills/conversation-handoff && cp -R skills/conversation-handoff ~/.codex/skills/
test ! -e ~/.codex/skills/update-all-skills && test ! -L ~/.codex/skills/update-all-skills && cp -R skills/update-all-skills ~/.codex/skills/
test ! -e ~/.codex/skills/skillforge-update && test ! -L ~/.codex/skills/skillforge-update && cp -R skills/skillforge-update ~/.codex/skills/
```

复制前检查目标是否已有同名目录，以免覆盖已有文件。技能目录位置和发现方式取决于宿主与配置；按实际环境调整，并在新会话中确认技能已被发现。若希望简短口令自动触发，还需在生效的全局或项目 `AGENTS.md` 中配置相应路由，例如：

```markdown
当用户发送「配置执行治理」或「执行治理」时，使用 codex-execution-guard 技能。
按 agent-delegation-policy 技能的派发模式工作；默认按需派发，明确选择全量委派后才委派全部任务；当用户单独发送「修改子智能体调度」「修改智能体调度」「设置智能体调度档位」或「重新设置智能体调度档位」时，使用该技能。
当用户单独发送「优化配置」时，使用 codex-config-optimize 技能。
当用户查看发送「恢复工作」，交接发送「开始交接」时，使用 conversation-handoff 技能。
当用户单独发送「更新技能」或「更新skill」时，使用 update-all-skills；用户要求「仅检查本机全部技能」时使用该技能只读检查。
当用户要求「检查 SkillForge 技能更新」或「更新 SkillForge 技能」时，使用 skillforge-update 技能；发现可安全更新的已安装 SkillForge 技能时执行更新。明确要求「仅检查 SkillForge 技能更新」时只读。
```

也可以在支持技能调用的宿主中明确点名技能。讨论、引用或编辑触发词不应被当成交接指令。

## 检查更新

安装 skillforge-update 后，在 Codex 中发送「仅检查 SkillForge 技能更新」查看版本。决定安装时发送「更新 SkillForge 技能」。注意，发送「检查 SkillForge 技能更新」也会自动安装可安全更新的版本。

也可以在终端选择下面的一行运行（Python 3.10+）。只想查看时仅运行第一行。

```sh
python3 ~/.codex/skills/skillforge-update/scripts/update.py --skills-dir ~/.codex/skills check
python3 ~/.codex/skills/skillforge-update/scripts/update.py --skills-dir ~/.codex/skills update
```

第一条命令仅检查，第二条命令检查并自动更新可安全更新的已安装技能。更新前核对本机完整文件指纹，下载内容固定在 GitHub main 的同一 commit 并逐文件校验。未知旧版及本机自定义内容会保留，能够识别的原版无版本旧安装可自动迁移，包括初始公开版本的完整目录安装和仅复制原始 SKILL.md 的安装。原件备份位于所选技能目录的同级 `skillforge-backups`，可按备份 ID 回滚。详见 [更新技能说明](skills/skillforge-update/README.md)。

## 发布维护

技能、自动化模板、一次性提示词分别放在 `skills/`、`automations/`、`prompts/`。自动化模板单独维护版本号、中文 README、可复制的 PROMPT.md 和模拟对话图。下方技能清单只管理可安装技能，不会同步修改已经运行的定时任务。

维护者修改某个技能目录内的文件时，按兼容性影响单独提升该技能的稳定语义版本号。新增技能从独立版本开始。同步首页目录的版本显示，运行：

```sh
python3 tools/build_manifest.py
python3 tools/build_manifest.py --check
python3 tools/release_check.py
python3 -m unittest discover -s tests
```

生成器保留既有发布的版本指纹，并拒绝在同一版本下替换内容。用于识别无版本旧安装的指纹须与可验证的原发布目录完全一致。文件资源使用可移植的 ASCII 文件名，脚本和资源纳入各自版本清单；新增文本格式时同步维护 .gitattributes 的 LF 换行规则，以便跨平台核对发布文件指纹。校验并按项目约定提交发布后，从 GitHub main 核对实际清单。

## 安全与兼容性

- 技能不会替代当前平台规则和用户授权。检查操作范围，保护凭据、私有历史和配置；配置优化会按技能要求创建本地备份并验证恢复。
- 配置优化依赖实际环境的配置入口、可用工具和验证能力；具体路径及本地能力库脚本只是可选示例，不假设每台机器存在。
- 对话交接需要宿主提供可用的对话创建、读取、标题修改等能力；目标模式还需相应目标工具。普通聊天环境可能无法执行完整交接，应按技能说明报告缺口。
- 交接要求核实并保持旧主对话的完整模型 ID，不能确认或不支持时停止。创建时尝试使用 `thinking: "low"`；原模型不支持时省略该参数，不更换模型。实际接口和可用参数以宿主为准。
- 发布或分享技能前，应检查是否包含私人数据、凭据、内部路径，以及是否拥有分享相关内容的权利。

本仓库尚未选择或声明开源许可证；使用和再分发权限请向权利人确认。
