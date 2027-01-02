# MIO · Dot 与 Codex 故障修复 3.0.0

## 一句话安装

在需维护的电脑上、Codex 仍可用时，打开 **Codex 全局（无项目）对话**，复制发送：

~~~text
请安装 https://github.com/xiemin2161/mio-skillforge/tree/main/skills/mio-dot-codex-repair ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
~~~

无需手动复制目录。建议在设备正常时预先安装。安装只登记技能，不诊断、不启动或重启客户端、不改变代理设置。若桌面已断开且未事先安装，仍在线的 Dot 可在具备合法读取技能和目标电脑能力时辅助；无法连接的 Dot 和 Codex 都不能替代用户的独立恢复入口。

## 常用指令

直接说你要做什么，不必记口令。下方各示例均在指定已授权设备范围内；只讨论如何操作、引用示例或询问含义不会执行实际修改。

| 发送口令 | 发送位置 | 能帮你完成什么 | 自然语言触发示例 |
| --- | --- | --- | --- |
| `诊断 Dot 与 Codex 故障` | 受影响设备 Codex 全局对话；或仍在线、有权限的 Dot 私聊 | 区分设备在线、实际原对话工具、WebSocket、代理与认证等，先只读报告证据和可能措施。默认离线；经明确许可才查询官方网络资料或执行无凭据探针。 | Dot 能访问电脑，但无法读取原来的 Codex 对话，请只诊断找原因。<br>请核对这台电脑的 Codex 远控为什么超时，不改代理、不重启。 |
| `修复 Dot 与 Codex 连接` | 受影响设备 Codex 全局对话；或仍在线、有权限的 Dot 私聊 | 根据证据提供最小可回滚措施；必须先确认无活跃任务、独立恢复入口及明确批准，才执行实际恢复。 | 帮我修复在线电脑无法接收 Codex 消息的问题，先给出影响和可回退方案。<br>核实代理路径问题后，按最小应用级措施恢复；执行前让我确认。 |
| `验证 Dot 与 Codex 连接恢复` | 原失败的 Codex 对话/入口；或仍在线、能合法操作该设备的 Dot 私聊 | 真实连接稳定至少 60 秒并读取原对话；写入必须另有明确授权，只投递一次，回执不明不重投。 | 请从原来失败的入口重新读取原对话，检查连接保持稳定，不发送消息。<br>核对是否已经恢复原线程读写；如需测试发送先取得我的批准。 |
| `核对 Codex 当前回合权限` | 受影响的原 Codex 项目对话；或仍可访问同机原对话的 Dot 私聊 | 对比已保存完整访问与真实当前回合有效权限；只读先行。确需恢复时由用户确认并只停止原任务当前回合，在原对话接续，不改全局权限。 | 我已经选择完整访问，却还要批准普通项目操作，请看看当前回合实际权限。<br>这个对话权限好像没生效，先保留进度，说明如何在原对话安全接着做。 |
| `诊断远程窗口超时` | 受影响设备 Codex 全局对话；或仍在线、有权限的 Dot 私聊 | 区分原生消息与窗口通道。结果未知先对账，只重建现有工具会话与真实窗口绑定，单目标有界只读复测；不会自动重启客户端。 | Dot 能发原对话消息，但读窗口超时，请先只读查一下。<br>读取窗口时工具会话重置了，请恢复当前窗口，别重复刚才可能已成功的提交。 |

## 从症状判断原因

设备显示在线、浏览器能打开网页、局域网接口可达，都不足以证明 Dot 能读取或向原 Codex 对话派任务。该技能默认先本地离线诊断，只有明确允许外网查询才核实官方状态及资料，区分本机工具与远程消息链、浏览器、代理 DNS/TLS、账户与设备权限、GitHub 限流和 VM guest agent 的问题。只有真实证据指向某一层，才实施对应措施，不重建对话，也不把某个无凭据 HTTP 401 当作已登录或完整恢复。

- [症状、官方参考和最小脱敏探针](references/diagnosis.md)：默认本地只读、不访问网络，已授权时可用可信代理、实际随附 Node 做限时对照。Python 3.10+；Node 网络探针仅在人工核验官方来源、签名及实际支持的可信普通可执行文件后使用；脚本不自动验签，无法核验时不执行。
- [回合权限与远程窗口](references/turn-and-window.md)：Full Access 已保存但有效权限不一致时，保存成果、用户停止该原任务当前回合、原对话新回合真实复查（不改全局权限）。窗口超时而原生消息正常时，查不确定副作用后只重建工具会话、分开目标有界只读验证。不把真实审批、代理、TCC 或其他假设当故障已证。可选 [离线辅助分类](scripts/classify.py) 不读取任何真实宿主状态。
- [应用级恢复、回滚及真实验收](references/recovery.md)：应用级启动方案在多个匿名真实 macOS 安装环境有有限恢复证据，须分别报告原对话读写；官方诊断全部通过或普通网页可达仍不能代替原对话验收，不是官方全平台修复或永久保证。需正常退出目标客户端，先确认任务空闲、可独立恢复、用户明确批准。不能在自身唯一连接中自断。回读原真实连接和原线程；经授权只发送一次，未知结果不能重发。

示例流程的结果必须来自实际工具回执；本技能不会自动修改系统代理、DNS、TUN、启动服务或网络安全设置，不会读取账户凭据、重绑设备、删历史或强行结束进程。已验证的旧回合权限不一致及窗口读操作慢/超时均为匿名个案，只说明当次恢复。应用级环境可能由其子进程继承，影响本机开发工具、Git 与局域网访问；批准前说明并核对既有 NO_PROXY，恢复后复核代表性相邻工作。正常 Dock 重启不保证继承本次应用级环境。

![Dot 与 Codex 故障修复模拟对话](tutorial.svg)

## 开发与参考来源

- 自行开发：分层诊断、脱敏探针、应用启动级恢复门槛及验收回滚流程。新增当前回合有效权限和独立窗口的分类、局部恢复及回执复核。真实测试仅为匿名案例，运行环境和授权不同需重新核实。
- 参考 Node.js 官方 [启动时环境代理](https://nodejs.org/api/cli.html#node_use_env_proxy1)、[HTTP 自定义 agent 与 NO_PROXY](https://nodejs.org/api/http.html#no_proxy-format)：代理配置及大小写/IP 范围边界；OpenAI [网络建议](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps)、[Remote connections](https://learn.chatgpt.com/docs/remote-connections) 和 [服务状态](https://status.openai.com/)：连接条件与网络要求；GitHub [REST 限流](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)：限流判断和退避。
- 社区现象参考：LinkRogers 的 [#53992](https://github.com/openai/codex/issues/53992)（macOS 配对/系统代理链），xc1427 的 [#49829](https://github.com/openai/codex/issues/49829)（Dot 任务恢复与自定义 WebSocket 代理路径），727997651-png 的 [#55897](https://github.com/openai/codex/issues/55897)（Windows Dot 读原线程失败、桌面成功及 durable 超时相关性）。查阅时三个问题均未关闭。仅借鉴故障现象及区分路径的方法，社区回复不等于官方修复，未复制第三方代码。运行时须重新核实原帖及最新官方资料。

- OpenAI 官方 [安全与审批](https://learn.chatgpt.com/docs/agent-approvals-security)：实际沙箱、审批策略、受管控制与不同执行环境的边界；保存的界面选择不替代实际回合证据。
- 社区现象参考（不是修复依据）：andrewneilson [#21839](https://github.com/openai/codex/issues/21839)、Venegrad [#63033](https://github.com/openai/codex/issues/63033) 的既有或新会话 Full Access 异常；masterAIGC [#49662](https://github.com/openai/codex/issues/49662)、harikapk98 [#45279](https://github.com/openai/codex/issues/45279)、Asterracy [#64568](https://github.com/openai/codex/issues/64568)、kreitter [#38700](https://github.com/openai/codex/issues/38700) 的窗口超时/工具状态与副作用观测。仅引用公开现象、设计分层和保守复测，不复制其代码，不推断本机相同原因。
