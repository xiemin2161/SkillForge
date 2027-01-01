# 来源识别与批量检查

本表是本机安装经验的候选路线。目录、版本、包格式、发布路径、授权及管理方式可能变化，每次以现场证据和有效官方响应为准。

## 发现

- 按当前宿主配置确认活动技能根、归档目录、插件缓存及管理器库；脚本默认路径仅是候选，按实际情况补充或忽略。
- 保留嵌套技能的入口与父发布包关系。软链检查链接文本与真实路径，未知链接子树不自动递归，应按实际管理根补充扫描；不同实体分别判断。
- 系统技能、插件缓存和管理器托管条目分别记录实际启用状态与所有者，只通过宿主支持的技能级机制处理；没有此机制时保留并报告。

## 来源优先级和历史证据

1. 当前官方来源和有效发布版本、安装锁、包/文件签名、Git remote 与 commit、可信官方发行说明；当前文件目录的 LICENSE、版本和资源结构。
2. 旧更新的已核实记录，用于定位上游路径和三方比较的基线，不能直接当成当前 HEAD。按需查阅本机已核实的私有备份与来源记录；例如有效配置根下历史的 `backups/third-party-skills-*/applied.json`、`backups/archived-skills-*/manifest.json` 和 `skill-update-backups/managed-*`，以实际目录为准。只读取所需字段，保留状态为未确认的历史项。旧备份脚本仅作为数据参考。
3. 现场发现的其他官方渠道。对源码组织、许可证和既有基线作归属核实后才能更新；相似名称和搜索结果不能独自证明来源。

### SkillForge

若发现官方旧ID，先按安装约定安全自举/迁移，保持更新范围；完整读取当前已安装的 `mivuo-skillforge-update/SKILL.md`，使用其实际 `scripts/update.py` 对授权范围中的各实际根执行 `--skills-dir ROOT update` 或明确只读时 `check`。优先取得一次当前 official main commit 与清单，将返回版本/commit/指纹判断分别记录；若工具只能逐根获取，核对各次 commit 并报告漂移。按更新器的原生校验、备份和回滚路径执行，避免另写替换逻辑或重新覆盖这些项目。独立核实更新后的版本、树及运行入口。归档中若确有同一来源发布技能仍按其真实目录处理，不激活技能。不能识别的改写版保留。

### 管理器托管与锁定安装

检查实际管理器的安装记录、锁文件、目标路径、可用更新机制和作用范围。仅当官方技能级更新机制适用于已安装条目且不会覆盖本地定制、改变其他软件或同步其他设备时使用；否则保留并报告。不要依据同名项目推断来源。

### 普通第三方与归档

利用可信安装记录定位官方仓库及精确上游路径，确认当前默认分支或稳定发布的版本和 commit。按来源一次获取固定版本的只读候选树；历史记录只能帮助定位，不是最新版本证明。要进行三方比较必须取得可信旧基线；来源不明、上游撤下或无法验证的条目保持原样。

### 可核实的公开来源候选

以下是公开仓库的查找起点。仅当本机安装记录与实际官方路径、版本和内容能够对应时使用。

| 组 | 候选官方仓库 |
| --- | --- |
| GameDev | `gamedev-skills/awesome-gamedev-agent-skills` |
| Lark | `larksuite/cli`；仅更新已安装技能，检查它们与已安装 CLI 的兼容性 |
| Matt | `mattpocock/skills`，同一仓库的 engineering/misc 等实际路径，包括常驻与归档；已撤下的项保留 |
| Oil 开源 | `oil-oil/oil-dev-skills`，另有旧 `oil-oil/oil-delegate` 独立仓库，需核实正式继承关系；`oil-oil/oil-ui`、`oil-oil/draw-ui` |
| 其他归档 | `DietrichGebert/ponytail`、`GenielabsOpenSource/spine-animation-ai`、`feitangyuan/motion-web`、`emilkowalski/skills`、`wechatpay-apiv3/wechatpay-skills`、`wechatpay-apiv3/wechatpay-global-skills` |
| 其他常驻 | `anthropics/skills`、`emilkowalski/skills`、`thedesignproject/agent-skills`、`pbakaus/impeccable`、`Leonxlnx/taste-skill`、`shadcn-ui/ui`、`fnnas-labs/fnos-cli-skill`、`nexu-io/opengame`、`nexu-io/openmotion`、`nextlevelbuilder/ui-ux-pro-max-skill`、`vercel-labs/agent-skills`、`bradautomates/claude-video` |

### 有授权的发行包

核对官方发行渠道、当前版本、实际授权、候选包和哈希。仅更新已授权的同一技能；费用或授权范围不明时保留。只向已核实的官方 HTTPS 主机提供所需凭据，不向重定向目标、日志或其他站点泄露；签名下载地址须独立验证并使用无授权头请求。
