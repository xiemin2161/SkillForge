# 回合权限与远程窗口：分开诊断，局部恢复

仅在当前明确请求的范围处理，以下分支不提供新授权；只读证据优先。已成功的原任务、项目文件、设备绑定、凭据及原审批规则均保持。不要因为一种功能失败，把整个连接、权限或网络判成坏。

## 1. UI 已保存 Full Access，实际回合仍请求普通沙箱审批

[官方安全与审批](https://learn.chatgpt.com/docs/agent-approvals-security) 区分沙箱可执行范围、审批策略以及不同执行环境的要求；受管配置或更高层限制优先，界面上的偏好不是当前回合权限证明。独立工具授权、受管策略与敏感/外部操作的审批，不因 Full Access 或 `never` 消失。

### 先核对

1. 同一台设备、同一原对话、同一实际任务回合；核对官方 UI 当前/已保存选择以及可信工具返回的**该回合实际** `sandbox_mode`、`approval_policy`，不要只读旧配置或相信代理复述。只记录匿名类别；桌面、Dot 本机执行、云容器等不是同一执行策略。
2. 明确弹窗对应普通命令的沙箱边界，还是工具、账号、工作区管理、受管设备/安全规则、敏感动作自身权限。若是后者，遵守真实审批；不把它判为权限陈旧，也不要求关闭审批。宿主不提供当前有效策略、设备绑定不明或管理策略可能限制时，先只读澄清。
3. 在同一可信操作路径，只有已合法设置/允许 Full Access，当前回合实际仍为 `workspace-write` 和 `on-request`、普通项目操作受这个权限阻断，且未发现更高层限制时，才把它标作**已观测权限不一致**。此模式可能是旧回合继续沿用原权限；技术根因仍不能仅靠现象确定。无需人为触发新的高风险动作或访问沙箱外文件来证明。

### 最小恢复

- 先保存已经完成的成果、命令结果、原任务的剩余清单及原权限证据；若有在途写入、审批、上传或投递结果未知，核对真实回执、等待安全检查点。仅记录进度，不为验证改实际业务数据。
- 说明“当前回合可能仍沿用旧有效权限”，展示证据。经用户对**该原任务/回合**明确确认后，由用户在原对话界面针对当前回合点击停止（不是退出客户端，不停止其他任务，不删会话）。无法安全停止则等待或报告阻塞。不重复启动任务；未获批准只提供方案。
- 保持同一原对话、原项目，从保存的检查点开始一个真正的新回合。重新读取新回合的**实际**模式（不能仅凭界面选择），核对符合用户原已授权的选择；如当前实际明确为 `danger-full-access` / `never`，使用原本已授权且未完成的普通操作做有限验收，或只核实际回合策略并标记操作未测。不可据此扩大授权、移除真实审批、执行未批准的任务；若未生效、不符合或出现新错误，停止重复尝试并核对官方策略/版本。不得更改全局/项目安全配置、凭据、业务授权、设备绑定或创建替代对话。
- 回滚/停止：没有持久配置改变，不能恢复已结束的旧回合；保留其证据和项目原成果。如新回合不安全或不可用，保持原对话和检查点，等待用户决定普通恢复或支持处理。若原写入结果不明，只查该操作，不重投。分别报告实际模式是否恢复、原操作是否成功及仍需审批的事项。

**匿名本地观察：** 一次 macOS 上桌面客户端版本 26.1218.102019 中，已保存 Full Access 的原任务回合实际返回 `workspace-write` / `on-request`。用户停止该任务后，同一原对话新回合实际为 `danger-full-access` / `never`，已授权工作继续运行。仅证实该次回合切换后有效权限与任务恢复，不是能适用于所有客户端的永久补丁。没有改全局安全设置或凭据。社区的 [#21839](https://github.com/openai/codex/issues/21839) 和 [#63033](https://github.com/openai/codex/issues/63033) 报告过类似权限不一致；它们不是本例已确定根因或官方修复。

## 2. Computer Use 远程窗口超时（包括 CUA getState / getApp）

### 先区分真实路径

| 路径 | 最小核对 | 不能据此推断 |
| --- | --- | --- |
| 原生 Codex 原对话 | 已授权同一设备/原线程实际 read；发送只看已有回执，确需另发则原有单次明确授权与幂等边界 | 原对话成功不能证明 UI/窗口通道也正常。 |
| Computer Use 综合状态 | 如宿主确实支持，只读且有界的库存读取，检查实际 apps/browser 返回 | 在线或应用列表不证明目标窗口 AX 树可用。 |
| 单个目标窗口 | 从最新工具文档确认目标，按真实窗口返回或 AX（辅助功能）树核对目标内容可访问 | 一个窗口可读不是所有应用可控，更不是点击、登录、发布等写入通过。 |

### 有界局部恢复

1. 确认同机与目标、实际报错类型、调用种类、配置的截止时限与真实墙钟耗时。一次 `timeout`、`kernel reset` 或 `Transport closed` 不能确定是代理、TCC 权限、helper 泄漏还是远程 transport 本身。应用进程存在、全局网络通、原线程读写成功均不代替实际窗口。
2. 若先前点击、输入、上传、提交或派发的结果不明，先用真实应用/原任务回执只读查证。会话超时并不证明动作未生效。不能重放整个指令批次、重复点击或重复提交；无证据时保持未知并停止该项。
3. 在没有未知写入、且合法宿主工具支持时，仅针对 **现有工具会话** 的状态失效：按当前工具公开的 reset/新会话流程恢复，重新读取工具文档或绑定可访问目标，再取得最新 AX/窗口状态。旧会话变量、句柄、索引或点位均不得复用。reset 只清工具会话上下文，不表示桌面应用已重启或取消业务操作。没有工具能力就如实报告，不以其他权限绕过。
4. 优先一个具体的已知安全窗口、一次只读调用（例如支持 CUA 的宿主新会话单独 `cua.getApp("com.apple.finder")`）；确需库存时单独 `cua.getState()`。不要同一调用串多次 UI 操作/等待或全量抓取。结合已知实际耗时和宿主允许的参数，一次有界调用可选较合理上限（如45–60秒），记录实际耗时与结果；不是固定全局设置，也不能把延长超时作为根治或保证取消。不默认循环。如果此次仍失败，暂停同类反复调用，保持其他已验证入口正常。
5. 仅当故障真实重现、局部恢复无效且用户批准，才提出官方已可用版本升级或一次安全正常重启目标客户端；须先核实活跃任务、未知写入、独立恢复入口及相邻工作，按 [恢复与回滚](recovery.md) 的原边界执行。若未经确认不停止用户客户端或原任务。不强杀、不清 TCC、权限数据库、缓存、设备绑定或改网络/TUN/防火墙，不安装非官方 helper，不把其他问题帖的诊断措施自动执行。
6. 验收：实际目标窗口成功返回当前有效 AX/页面结构或所需的授权只读状态；再次确认业务入口区分和未测试功能。若测试目标只是库存，明确仅库存恢复；若目标只是 Finder，不能宣称 Safari 或用户指定应用已恢复。未经审批不测试点击/提交。没有持久配置变更时无需改回系统；失败保留工作及回执，退出失效工具会话、通过独立合法入口继续可用的已授权项目；重启/升级未授权则不做，已批准应用变更按原回滚流程核验。

**匿名本地观察：** 一次只读 `getState` 30秒上限触发 kernel reset。新工具会话单独以45秒上限重新读库存，实际约42.51秒得到应用与浏览器库存；随后以60秒上限单独读取 Finder，约13.55秒得到完整窗口 AX 树，无点击或修改。同一时期原生 Codex 原对话读取约0.4秒、既有获准发送约2.6秒返回真实新回合。由此可证当次 GUI 读路径局部恢复，首轮综合库存/初始化较慢；没有查明根因，不保证长期稳定，也不代表原生 Codex WebSocket 故障或其他目标窗口均通过。社区 [#45279](https://github.com/openai/codex/issues/45279)、[#49662](https://github.com/openai/codex/issues/49662)、[#64568](https://github.com/openai/codex/issues/64568)、[#38700](https://github.com/openai/codex/issues/38700) 分别描述窗口/库存超时、原生控制独立失败、回合变量丢失或已生效写入、超时后电源断言残留等观测；不能把其中一种原因或修法套给本机。

## 3. 离线辅助分类（可选）

[脚本](../scripts/classify.py) 仅根据操作者已经实际观察并脱敏的有限字段提供下一步建议。Python 3.10+，标准库；它不查询 UI、线程、日志、网络、配置或进程，不修改文件、启动/停止应用、授予权限或发送消息。不要输入路径、真实对话/回合ID、账号或日志原文。未核实字段保留 null/unknown，不能填成成功。输出仅是对输入的分类，不是独立宿主验收；退出0仅表示分类完成，退出2为输入不符合定义。

~~~sh
python3 -B scripts/classify.py <<'JSON'
{"case":"effective_permissions","same_scope":true,"current_turn_evidence":true,"saved_full_access":true,"policy":"allows_saved","gate":"sandbox_execution","sandbox":"workspace-write","approval":"on-request","checkpoint_safe":true,"pending_write":false,"new_turn":null}
JSON
~~~

这是虚构输入；可能输出 `effective_mode_mismatch`。`policy` 只能在可信实际管理/宿主证据确认该授权允许时使用 `allows_saved`，否则是 `restricts` 或 `unknown`；`gate` 需确认 `sandbox_execution`，否则使用 `tool_permission`、`high_risk_action`、`other` 或 `unknown`。布尔证据用 true/false/null；`pending_write:false` 仅在已核实没有不确定副作用时使用。核验新回合后再输入 `new_turn` 对象，字段为 `same_thread`、`new_turn_verified`、`current_turn_evidence`、`policy`、`sandbox`、`approval`、`ordinary_operation_verified`（实际授权普通操作仍未核验则 null）。原同一对话未核实不得填 true。

~~~sh
python3 -B scripts/classify.py <<'JSON'
{"case":"gui_timeout","same_device":true,"first_probe":{"result":"timeout_reset","elapsed_ms":30010,"limit_ms":30000},"inventory_retest":{"result":"usable","elapsed_ms":41000,"limit_ms":45000},"target_retest":{"result":"usable","elapsed_ms":14000,"limit_ms":60000},"target_matches_requested":true,"retest_session_verified":true,"native_read":true,"native_send":null,"mutation_unknown":false}
JSON
~~~

GUI 各 probe 无实证时为 null；其余 `result` 允许 `timeout_reset`、`timeout`、`transport_closed`、`usable`、`partial`，观测与设定耗时为正整数毫秒（最大3600000），两者分别报告，不假设时限一定实际生效。只有实际库存/窗口确实可用才填 usable，不是调用返回即成功。只有实际复测了原请求的目标才填 `target_matches_requested:true`；仅测其他 Finder 窗口、或目标身份不明时分别填 false/null。仅已核实是恢复后的当前新工具会话才填 `retest_session_verified:true`。原生对话 read/send 各独立，只根据已确认结果填写；没有真实发送回执为 null。若曾有不确定副作用，填 `mutation_unknown:true`；未核实时 null，恢复优先只读对账。无业务写入时不额外发测试消息。
