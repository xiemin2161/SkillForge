<p align="center">
  <img src="assets/skillforge.png" width="132" height="132" alt="Mivuo SkillForge 橙色键帽标志">
</p>

# Mivuo SkillForge（米沃技能工坊）

**项目版本：V1.0.1** · 在 V1.0.0 正式命名迁移基础上的维护更新。

按你希望 AI 完成工作的方式选择入口。安装技能、设置定时任务和复制一次性提示词分别使用不同的目录。

| 分类 | 适合什么需求 | 怎么开始 |
| --- | --- | --- |
| [Skills · 技能库](#技能目录) | 在 Codex 或支持技能的 Dot 中重复使用一套操作流程 | [安装所需技能](#安装)，再直接说需求或发送兼容口令 |
| [Automations · 自动化任务库](automations/README.md) | 让应用按指定时间重复执行 | 复制完整模板到目标应用，发送后核对任务状态 |
| [Prompts · 提示词库](prompts/README.md) | 单次对话直接使用 | 无需安装，首批独立提示词待收录 |

## Automations · 自动化任务库

| 模板 | 版本 | 在哪里用 | 快捷入口 | 开发与参考来源 |
| --- | --- | --- | --- | --- |
| [Codex 额度重置监控](automations/codex-reset-monitor/README.md) | 1.0.2 | Dot · 北京时间每天 09:00 至 23:00，每 2 小时一次 | [完整提示词](automations/codex-reset-monitor/PROMPT.md) | 自行开发（基于维护者提供的 Dot 任务） |

打开[完整提示词](automations/codex-reset-monitor/PROMPT.md)，复制代码块全文到 Dot 对话中发送。模板会要求每轮汇总一次官方动态和第三方预测，不查询个人账户。仅浏览仓库不会创建任务。

## Prompts · 提示词库

| 提示词 | 版本 | 适用场景 | 快捷入口 | 开发与参考来源 |
| --- | --- | --- | --- | --- |
| 暂无独立条目 | — | — | — | — |

[查看一次性提示词目录](prompts/README.md)。这里预留给直接复制到对话中使用的独立提示词。

## 技能目录

首次使用请复制[一句话安装提示词](#安装)发给 Codex 全局（无项目）对话。安装后，在表中指定的宿主对话直接用自然语言描述要做什么（默认 Codex，Dot 全域开发管家在个人 Dot 私聊），无需记固定口令；旧快捷口令仍有效。每个详情页都含常用及高级指令、发送位置、实际作用和可直接发送的自然语言示例。明确请求才执行，引用、讨论、询问用法不改设置；查询与执行按原授权边界区分。

只查一个项目时，在该项目对话中发送「执行治理」。查全部已登记项目时，在不属于任何项目的对话中发送「执行治理」。

| 技能 | 版本 | 用途 | 在对应宿主对话中发送 | 开发与参考来源 |
| --- | --- | --- | --- | --- |
| [Mivuo · 项目专属验收](skills/mivuo-project-acceptance/README.md) | 2.0.0 | 生成项目清单，实测成功和失败路径 | Codex 对应项目对话发送「配置项目验收」或「项目验收」 | 参考 @poteto · [/create-verification-skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) |
| [Mivuo · 自动复盘与防错](skills/mivuo-review-prevention/README.md) | 2.0.0 | 去重独立事件，按证据建议回归测试 | Codex 对应项目对话发送「自动复盘」 | 参考 @poteto · [/reflect](https://github.com/cursor/plugins/blob/main/pstack/skills/reflect/SKILL.md) 和 @poteto · [/correct](https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md) |
| [Mivuo · 执行治理](skills/mivuo-codex-execution-guard/README.md) | 2.0.0 | 项目内仅查当前项目，无项目时查全部登记项目，按报告多选处理，支持大日志定位 | Codex 全局对话发送「配置执行治理」；项目或全局对话发送「执行治理」 | 参考 AI樟榆树的[执行治理提示词（视频）](https://www.bilibili.com/video/BV1jb1fztELr/) |
| [Mivuo · 子智能体调度管理](skills/mivuo-agent-delegation-policy/README.md) | 2.0.0 | 高风险主动质疑，按需派发、全量委派、并行协作或 Dot 全量委派，支持四套配置组（含满配自主选模）、自定义档位及独立验收 | Codex 全局或项目对话发送「修改子智能体调度」「临时满配」「开启Dot模式」或「验证Dot模型」，具体范围见详情 | 调度与分档自行开发。高风险质疑参考 @poteto · [/interrogate](https://github.com/cursor/plugins/blob/main/pstack/skills/interrogate/SKILL.md)。Dot 调度与验收自行开发，原生代理分工参考野生学长Orime 的[《ChatGPT Dot 五种超绝用法》](https://www.bilibili.com/video/BV1GY2kzCE6g/) |
| [Mivuo · Dot 全域开发管家（推荐）](skills/mivuo-dot-project-manager/README.md) | 2.0.0 | 核心目标是用纯 Dot 原生开发代替 Codex 开发，从而达到 Codex 开发额度零消耗；支持多设备接管及可选 Codex 兼容模式 | 在 Dot 私聊直接说要接管、切换或查询哪些项目；兼容「配置 Dot 开发」「查看 Dot 工作」「检测 Dot 最高模型」 | 自行开发；平台能力参考 [OpenAI Dot](https://learn.chatgpt.com/docs/dots/computers-and-apps) |
| [Mivuo · Dot 与 Codex 故障修复](skills/mivuo-dot-codex-repair/README.md) | 2.0.1 | 远控、当前回合权限不一致、Computer Use 窗口超时的分层诊断与最小恢复 | 受影响设备 Codex 全局对话或仍在线且有权限的 Dot 私聊直接描述故障 | 自行开发；参考 Node.js [环境代理](https://nodejs.org/api/cli.html#node_use_env_proxy1)、[NO_PROXY](https://nodejs.org/api/http.html#no_proxy-format)、OpenAI [网络](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps)/[远程连接](https://learn.chatgpt.com/docs/remote-connections)、[GitHub 限流](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)；社区现象 LinkRogers [#53992](https://github.com/openai/codex/issues/53992)、xc1427 [#49829](https://github.com/openai/codex/issues/49829)、727997651-png [#55897](https://github.com/openai/codex/issues/55897)；OpenAI [安全与审批](https://learn.chatgpt.com/docs/agent-approvals-security)，社区现象 andrewneilson [#21839](https://github.com/openai/codex/issues/21839)、Venegrad [#63033](https://github.com/openai/codex/issues/63033)、masterAIGC [#49662](https://github.com/openai/codex/issues/49662)、harikapk98 [#45279](https://github.com/openai/codex/issues/45279)、Asterracy [#64568](https://github.com/openai/codex/issues/64568)、kreitter [#38700](https://github.com/openai/codex/issues/38700) |
| [Mivuo · Dot 生图](skills/mivuo-dot-imagegen/README.md) | 2.0.0 | 单张和批量生图，分项目保存 | Codex 对应项目或全局对话发送「开启Dot生图」 | 目录分级、文件库传输和校验自行开发，批量生图与本地保存思路参考野生学长Orime 的[《ChatGPT Dot 五种超绝用法》](https://www.bilibili.com/video/BV1GY2kzCE6g/) |
| [Mivuo · Dot 视频制作与剪辑](skills/mivuo-dot-video/README.md) | 2.0.0 | 本机剪辑、字幕、转场、配音、动效、合成与本地输出 | Codex 对应项目或全局对话发送「开启Dot视频」 | 视频制作与验收自行开发，Dot 本机调用与保存思路参考野生学长Orime 的[《ChatGPT Dot 五种超绝用法》](https://www.bilibili.com/video/BV1GY2kzCE6g/) |
| [Mivuo · Codex 配置优化](skills/mivuo-codex-config-optimize/README.md) | 2.0.0 | 按需加载专业角色和嵌套技能，审计规则、备份、实测输入及按时段分析用量 | Codex 全局对话发送「优化配置」；只读发送「仅审查 Codex 全局配置，不做修改」 | 参考 AI樟榆树的[配置优化提示词（视频）](https://www.bilibili.com/video/BV193UYz9Ey3/)及 @poteto · [/no-prose](https://github.com/cursor/plugins/blob/main/pstack/skills/no-prose/SKILL.md) |
| [Mivuo · 对话交接](skills/mivuo-conversation-handoff/README.md) | 2.0.0 | 只读恢复、手动/明确配置阈值的自动交接，后台工作不断、同项目同目录监督接管 | Codex 原项目对话发送「恢复工作」「开始交接」或「配置自动交接」 | 交接流程自行开发。恢复工作参考 @poteto · [/ketchup](https://github.com/cursor/plugins/blob/main/pstack/skills/ketchup/SKILL.md) |
| [Mivuo · 本机全量技能更新](skills/mivuo-update-all-skills/README.md) | 2.0.0 | 检查本机已安装和归档技能，并安全更新可信来源 | Codex 全局对话发送「仅检查本机全部技能」或「更新技能」 | 自行开发 |
| [Mivuo · SkillForge 技能更新](skills/mivuo-skillforge-update/README.md) | 2.0.0 | 检查 GitHub 并自动更新已安装的 SkillForge 技能 | Codex 全局对话发送「仅检查 SkillForge 技能更新」或「更新 SkillForge 技能」 | 自行开发 |

表中 @poteto 的原技能来自 [pstack](https://github.com/cursor/plugins/blob/main/pstack/README.md)，点击技能名可查看原始 SKILL.md。视频链接指向启发对应功能的提示词分享。

**子智能体调度管理 2.0.0**　在项目中发送「临时满配」仅当前对话生效，在无项目对话中发送则全局生效。局部优先，到期后回到仍有效的全局或原配置。[查看可复制的任务示例](skills/mivuo-agent-delegation-policy/README.md)，也可只为单项任务提速。

**Dot 全域开发管家 2.0.0**：2027-01-01 原生子智能体实测最高可用请求为 GPT-6.2 Astra / Ultra；后续可在 Dot 私聊发送「检测 Dot 最高模型」或「启用 Dot 最高模型」，以当前真实支持情况为准。

各技能独立使用稳定语义版本号（MAJOR.MINOR.PATCH）。每个发布目录的版本以其 SKILL.md 的 `metadata.version` 为准，完整文件 SHA-256 指纹和历史版本见 [版本清单](manifest-v2.json)。

## 安装

正式技能ID统一使用 `mivuo-` 前缀，本项目仍为同一 GitHub 仓库。官方新安装仅取[正式12项清单](manifest-v2.json)，不要直接扫描或安装整个仓库（内含旧客户端兼容用的完整历史包）。已有旧官方技能继续使用原口令；如仍运行旧更新器，先在同一宿主明确请求「先更新 Mivuo SkillForge 更新器，然后继续我原先选的技能」。旧程序自己不会无感改名。实际宿主禁用/自定义绑定只读核验后才[安全迁移](tools/INSTALLATION.md)，未知绑定保留；在原宿主及绑定写者不能可靠关闭时继续旧名普通更新，不自动改名。所有新ID首个独立版本2.0.0，旧指纹保留。


**无需终端、无需手动选择目录。** 在要安装技能的设备上打开 Codex 全局（无项目）对话，复制下方对应提示词并发送；Codex 会自动选择宿主默认位置、安装完整技能并核验版本。已安装的定制版本不会被强制覆盖。安装执行约定供 Codex 自动读取：[一键安装约定](tools/INSTALLATION.md)。

### 全部技能安装

一次安装技能工坊当前发布的全部技能，无需逐个选择。目前共 12 项。直接在 Codex 全局（无项目）对话发送：

```text
请从 https://github.com/xiemin2161/SkillForge 按 tools/INSTALLATION.md 一次性安装当前全部已发布技能，自动识别宿主默认位置，已有同版本跳过，安全更新旧原版，保留本机定制和较新版本，逐项核验版本及文件并汇报使用口令。
```

**全量安装会补齐缺少的技能，技能更新只更新已经安装的技能。** 安装完成不自动启用技能、创建任务或改变既有配置。

### 项目专属验收

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/project-acceptance ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### 自动复盘与防错

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/review-prevention ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### 执行治理

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/codex-execution-guard ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### 子智能体调度管理

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/agent-delegation-policy ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### Dot 全域开发管家（推荐）

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/dot-project-manager ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### Dot 与 Codex 故障修复

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/dot-codex-repair ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### Dot 生图

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/dot-imagegen ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### Dot 视频制作与剪辑

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/dot-video ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### Codex 配置优化

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/codex-config-optimize ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### 对话交接

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/conversation-handoff ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### 本机全量技能更新

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/update-all-skills ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

### SkillForge 技能更新

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/skillforge-update ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

Dot 全域开发管家安装完成后，在 Dot 私聊明确要求初始化开发管家（或发「初始化 Dot 工作模式」）；Dot 与 Codex 故障修复可在受影响设备的 Codex 全局对话或仍在线且有目标访问权限的 Dot 私聊直接说明症状；其余技能在详情页对应的 Codex 对话直接说明需求。设备连接及其他原有确认仍由用户授权。

## 检查更新

仅更新已安装技能，不补装缺失项。首次安装全部，请使用上方「全部技能安装」提示词。

安装 skillforge-update 后，在当前设备 Codex 全局对话说「看看本机 SkillForge 技能有哪些新版，只报告」即可查看版本；明确要求安全更新时才安装。旧快捷口令「仅检查 SkillForge 技能更新」是只读，「更新 SkillForge 技能」及独立「检查 SkillForge 技能更新」仍自动安装可安全更新的版本。

更新器自动核验当前已安装技能和官方发布指纹，保留未知版本与自定义内容。没有安装更新器时，用上面的提示词先请 Codex 安装。回滚时可在 Codex 对话中发送「回滚 SkillForge 技能到指定备份」，并提供实际备份 ID。详见 [更新技能说明](skills/mivuo-skillforge-update/README.md)。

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
- 对话交接需要宿主提供可用的对话创建、读取、标题修改等能力；目标模式还需相应目标工具。普通聊天环境可能无法执行完整交接；自动功能默认关闭且需要真实宿主触发或已授权监督者，无后台能力时只在实际调用时检查，应按技能说明报告缺口。
- 交接要求核实并保持旧主对话的完整模型 ID，不能确认或不支持时停止。创建时尝试使用 `thinking: "low"`；原模型不支持时省略该参数，不更换模型。实际接口和可用参数以宿主为准。
- 发布或分享技能前，应检查是否包含私人数据、凭据、内部路径，以及是否拥有分享相关内容的权利。

本仓库尚未选择或声明开源许可证；使用和再分发权限请向权利人确认。
