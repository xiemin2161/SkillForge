# 自动复盘与防错 1.0.4

## 一句话安装

在要安装技能的设备上，打开 **Codex 全局（无项目）对话**，复制发送：

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/review-prevention ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

Codex 自动安装并校验；无需终端或指定目录。当前会话没加载新技能时，请按 Codex 提示新开会话。

## 常用指令

在 Codex 对话 发下面的口令。可以直接用自然语言描述同样的需求。

点击每个口令代码块右上角的 GitHub 复制图标，即可复制该条口令。

**自动复盘**

发送位置：Codex 当前有问题的项目对话

作用：检查当前项目重复发生的失败，定位共同根因并提出可验证的防错建议；不会自动改全局规则。

```text
自动复盘
```


[打开完整模拟对话长图](tutorial.svg)

![自动复盘与防错模拟对话](tutorial.svg)

在支持读取项目的 Codex 中使用，实际运行测试需要对应环境和执行权限。口令在对话框发送。若未识别，请新开项目对话并点名 `review-prevention`。

## 怎样复盘

在有问题的项目对话中单独发送「自动复盘」。默认只看当前任务和项目内相关证据，不后台扫描。若材料不足，可提供脱敏的任务编号、失败步骤和测试位置，再请求复盘。

看每个根因的独立事件数和最多三项建议。一次任务的重试只算一次。证据不足不新增长期规则，单次重大风险仍会提示。

回复「只看方案」停止，或回复「仅实施第 1 项，添加回归测试」。查看失败样例和正常对照结果。测试暴露业务错误时另行决定是否修复。无法复现时不能宣称已防止。写全局规则或记忆须分别授权。

## 开发与参考来源

- 参考 @poteto 的 [/reflect](https://github.com/cursor/plugins/blob/main/pstack/skills/reflect/SKILL.md)，从多次独立发生的问题中提炼改进建议。
- 参考 @poteto 的 [/correct](https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md)，把重复错误转化为回归测试或配置校验。
