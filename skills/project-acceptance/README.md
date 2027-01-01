# 项目专属验收 1.0.2

## 一句话安装

在 Codex 对话中复制发送：

```text
请安装 https://github.com/xiemin2161/SkillForge/tree/main/skills/project-acceptance ，按仓库的一键安装约定（tools/INSTALLATION.md）校验版本和完整文件，安装完成后告诉我使用口令。
```

Codex 自动安装到宿主默认位置并校验；无需终端或指定目录。当前会话没加载新技能时，请按 Codex 提示新开会话。

[打开完整模拟对话长图](tutorial.svg)

![项目专属验收模拟对话](tutorial.svg)

在支持读取项目的 Codex 中使用，实际运行测试需要对应环境和执行权限。口令在对话框发送。若未识别，请新开项目对话并点名 `project-acceptance`。

## 第一次配置

在 Codex 左侧选中项目，在对话框单独发送「配置项目验收」。核对入口、测试数据、预期结果和清理范围。回复「补充无效输入场景」调整，回复「取消」放弃，回复「保存到项目」才写入项目根目录的 `PROJECT_ACCEPTANCE.md`。已有文件先看差异。

## 每次验收

在该项目对话中单独发送「项目验收」。没有清单时按项目现状临时拟定，不强制保存。比如查询两人票价应返回 10，零人应拒绝。网页项目要从页面操作并核对最终状态。

查看每项的预期、实际、证据和结论。修复后可回复「只复验失败项」。单项复验不代表完整回归。缺环境、权限或入口时标为未验证，补齐后再次发送「项目验收」。本地结果不能证明已上线，重要交付仍需独立验收。

## 开发与参考来源

参考 @poteto 的 [/create-verification-skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md)，将项目的实际入口、操作步骤、预期结果和验证证据整理为可复用的验收清单。
