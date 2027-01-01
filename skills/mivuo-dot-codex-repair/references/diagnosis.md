# 症状与分层探针

## 先确定故障层

| 现象 | 优先核对 | 禁止误判 |
| --- | --- | --- |
| Dot 显示设备在线，能读本机文件或执行只读命令，但 list/read/send 原 Codex 对话超时，MCP -32000 或 durable open_timeout | 同机原生 Codex 能否读取同一已授权原对话；比对时间窗内云端消息通道初始化、连接、关闭状态 | 设备在线或原生桌面读取成功不是 Dot→Codex 成功；错误码也不是唯一病因。 |
| 界面已保存 Full Access，但原工作当前回合普通命令触发沙箱审批 | 同机同原对话当前回合可信 `sandbox_mode` / `approval_policy`、UI保存值、真实审批类型及受管权限；见 [回合权限分支](turn-and-window.md) | 不把工具/敏感动作审批当bug，不改全局规则、不以代理或重建对话代替原回合核验。 |
| Computer Use 的 getState/getApp 超时、kernel reset 或 Transport closed，而原生线程工具仍可读写 | 绑定同机实际目标，区分综合库存/目标AX/原生线程，记录实际耗时和工具回执；见 [窗口分支](turn-and-window.md) | 不能据此判定代理、TCC、helper或全链路故障；先查未知写入，勿重复点击/派发。 |
| Remote Control 配对码、手机远控失败 | 账号/工作区一致、设备未睡眠、官方支持的应用版本、单独 Remote Control 通道及实际配对权限 | 远控配对链与 durable 消息链可能独立故障。仅配对成功不代表 Dot 能读/发原线程。 |
| 仅浏览器、Chrome 扩展或本站工具超时 | 同一 URL 的合法浏览器会话、相关扩展连接与页面状态；区分网站问题、浏览器权限和工具侧超时 | 不把浏览器单项超时等同桌面远控坏掉，也不假造浏览器授权。 |
| 能远控桌面、VM guest agent 不通，或 LAN 服务不达 | 目标设备身份、LAN IP/端口、服务监听与真实应用请求；VM 管理界面及 guest agent 自身状态 | 外网网页、远控软件、PVE guest agent、本地执行和 Codex 消息是不同入口。不得因此重启 VM、网络设备或修改路由。 |
| DNS、连接或 TLS 失败 | 已批准的解析器、实际代理类型/监听端口、连接目标及 TLS 信任链；直接和代理结果分别报告 | 直连失败不等于官方宕机；合法代理可达不等于其支持应用长连接。不得禁用证书校验。 |
| 登录/授权/身份错误 | 官方登录及设备设置、实际账号/工作区和设备绑定，区分真实应用的 401/403、无凭据探针 401、权限拒绝 | 无凭据探针的 401 是可能的正常拒绝；不要读取令牌、复制凭据或盲目退出账号/解除绑定。 |
| GitHub 拉取 Skills 403/429，或公开资料暂不可用 | 检查已有实际 HTTP 状态、Retry-After、x-ratelimit-remaining/reset；只有获准外网查询才核实 GitHub 状态；按官方限流窗口等待 | GitHub 限流不是 OpenAI 网络故障、模型额度或 Dot 连接断开；不共享令牌、不更换身份逃避。 |

默认只读离线诊断；仅在用户明确允许本轮外网状态或公开资料查询时访问官方状态、文档及社区来源。未明确允许或网络不可用时标为未核实，不因诊断、编辑或提供链接而自动联网。官方状态页是总体信息，绿色不排除个别设备、工作区、账号和地区异常。若有对应事件，等待恢复后复测，不进行不必要本机改变。

## 最小证据

1. 只读取已授权本机版本/状态和对应故障时间窗。区分应用实际 durable 通道、WebSocket 握手和既有连接之后的长连接掉线。只记录非敏感错误类别、计数、时间、版本、HTTP 状态、TLS 校验成功与否、前后对照；不复制整个日志库、不读取 cookie、token、环境变量全集或原始进程参数。如果不能脱敏地读取日志，跳过。
2. 服务网络要允许正常 HTTPS 及对应 WSS Upgrade 和持续连接。普通网页或 curl HTTPS 200 不能证明 WebSocket Upgrade、认证、持久保活成功。代理 TLS 检验失败应检查可信配置或找管理员，不关闭校验。
3. 本机代理通过系统接口及现有用户设置识别实际启用的 HTTP(S) 地址、类型和端口，必要时核对该已批准端口监听；不得全端口扫描或盲猜代理。macOS 可只读查看系统代理状态（scutil --proxy；只私下检查并报告脱敏摘要），Windows 使用其官方设置或对应只读入口。PAC、SOCKS、TUN、浏览器代理和 Node 自定义代理的行为可能不同；必须核对实际传输实现。
4. 检查正在运行的官方客户端版本及其随附 Node（非任意 shell Node）的版本与能力。若需要确认当前正式安装包有无显式 proxyEnv agent，只读取确认相关的代码特征（存在/不存在/无法核实），不复制包内容、不注入、不改包。系统代理启用或 shell 环境正确，不代表 Electron/Node 子进程真正使用它们。
5. 如需最小网络对照，只在当前授权网络政策允许时选用下面脚本。先确认目标主机与实际故障端点对应；若应用新版端点不同，不把此探针当作它的证据。系统代理受管理、需要认证或无法确认本机 HTTP 端口时跳过脚本的网络分支，找管理员或用官方批准的诊断工具。

## 可重复的脱敏诊断

在技能目录执行：

~~~sh
python3 -B scripts/diagnose.py
~~~

默认输出当前进程中大小写代理变量的存在、是否冲突以及 Node 环境代理开关；没有网络/磁盘写入、无实际桌面进程环境或会话日志读取。Python 3.10+。可选传入已核实的正式安装包随附 Node 绝对路径以只读查询版本。仅在人工核实真实官方包来源、签名、实际 Node 可执行文件及物理路径并确认可信后，显式加 --verified-node；脚本只检查普通文件、名称、真实路径、执行位和主动确认标志，不会自动验证来源或签名。无法确认时不传该标志、不执行 Node，软链及经过软链的路径也不接受。

仅在用户明确批准对已核实的公网 durable 主机进行无凭据探针且允许使用既有本机 HTTP 代理时，助手可执行：

~~~sh
python3 -B scripts/diagnose.py --node "已核验的随附Node真实绝对路径" --verified-node --probe --proxy-port "本机实际HTTP代理端口"
~~~

用实际值替换占位符，不要照抄或猜测端口。脚本只连接请求指定的本机回环 HTTP 端口，然后使用一个独立 Node 子进程向固定公网主机 codex-cloud-backend.chatgpt.com:443 发出一次无凭据的标准 Upgrade 请求。不传账号、cookie、历史、原线程或其他敏感参数。不读取响应正文、不跟随跳转、不发送 WebSocket 帧、不打印原始异常。子进程隔离原环境与加载器，不修改应用或长期配置。该受控分支需所选 Node 至少支持显式代理 agent（依官方版本文档并以真实代理响应复核）。它仅用于无认证的本机 HTTP 代理；外部、认证、HTTPS/SOCKS/PAC 代理由管理员按实际支持方式另行诊断，不偷偷将协议改成 HTTP。

只有明确许可直接连接该官方目标且不违反网络管理策略时才额外加 --compare-default；会执行一次清除了代理变量的 Node 默认 agent 对照，透明代理/系统路由仍可能存在，不能证明物理直连。否则不试直连。每次连接总限时 8 秒（可设 2–15 秒）及子进程退出上限，不自动循环。只测试已知此固定端点，不接受任意 URL。脚本退出 0 表示生成了诊断报告，不是恢复成功；报告字段始终将 authenticated_application_recovery 标为 not_tested。代理有响应但 TLS 未被验证时，不能据此宣称目的端可达；可信 TLS 上获得 HTTP 401 只说明未授权 Upgrade 请求达到服务路径，不证明真实认证 WebSocket、远控或原对话读写成功。

## 权威资料与社区案例

- [Node.js NODE_USE_ENV_PROXY](https://nodejs.org/api/cli.html#node_use_env_proxy1)：启动时全局代理配置。对应用实际传输与各子进程，必须分别验证是否读取环境。
- [Node.js HTTP 内置代理与 NO_PROXY 格式](https://nodejs.org/api/http.html#no_proxy-format)：自定义 agent 可用 proxyEnv，Node 的小写变量优先于对应大写变量，明确支持 IP 范围写法；不能将 CIDR 当成所有 Node 版本支持的格式。
- [OpenAI 网络建议](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps)：HTTPS 之外还需要相应 WebSocket Upgrade、保活和受信任的 TLS；以实际产品文档和用户网络政策为准。
- [OpenAI Remote connections](https://learn.chatgpt.com/docs/remote-connections)：账户、工作区、在线设备、实际支持产品入口等要求。
- [GitHub REST 限流规则](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)：403/429 可能表示限流；先核实响应证据，等待 Retry-After 或窗口恢复；仅有限退避，仍失败即停止该数据源，不能因限流改网络或读取令牌。
- 社区报告在查阅时均为 Open：LinkRogers 的 [#53992](https://github.com/openai/codex/issues/53992) 记录 macOS Remote Control 代理路径异常，单独 durable 通道仍可能失败；xc1427 的 [#49829](https://github.com/openai/codex/issues/49829) 描述 Dot 任务恢复与自定义 WebSocket agent 代理路径，后续评论有应用启动环境的有限成功案例；727997651-png 的 [#55897](https://github.com/openai/codex/issues/55897) 记录 Windows Dot list/read 失败但桌面读取和本机执行正常、durable 超时的关联。它们是社区现象与回退判断参考，不是官方修复承诺，也不证明当前设备相同根因。仅在用户批准公开资料网络查询时重新核实原帖、版本及官方更新；不复制其代码或采用全局 TUN/防火墙修改。
