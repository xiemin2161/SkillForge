# Dot 生图 1.4.1

## 安装与开启

按[首页安装步骤](../../README.md#安装)安装本技能、dot-delegate 和 agent-delegation-policy，并配置口令。需要 macOS、Python 3.10 以上、sips 和已登录且支持 Dot 的 Codex CLI。原生传输需要连接目标电脑；浏览器备用路径另需 Ego Lite 与 ego-browser 技能。

在 Codex 对话中发送 `开启Dot生图`，再说「画一张雨夜石桥」或「生成三张国风壁纸，分别画山、海和竹林」。也可以发送 `查看Dot生图状态`、`关闭Dot生图` 或 `恢复Dot生图继承`。只改生图入口。项目开关优先于全局开关，未设置时跟随 Dot 调度模式。

## 保存与取回

项目中发送 `配置Dot生图目录 ~/Pictures/插画` 只设置当前项目。无项目时设置全局。用 `查看Dot生图目录` 核对，用 `恢复Dot生图默认目录` 清除当前覆盖。临时指定路径优先，其次是项目设置、项目素材规范、项目内 assets/dot-images。无项目时使用全局设置或 ~/Downloads/Dot-Images。项目导入和存储权限仍须遵守。

每批独立编号。出现电脑卡片时在 Dot 选择本机并点击连接。优先从 ChatGPT 文件库直传，失败时尝试登录同一账号下载原包。核对回执中的目录、张数、尺寸和哈希。若中断，发送「继续取回批号 DEMO 的原图」，替换为实际批号。未知状态不重投。模型、尺寸、速度和额度受账号及宿主能力影响。

![模拟对话与异常处理](tutorial.svg)

## 开发与参考来源

目录分级、文件库传输和校验自行开发，批量生图与本地保存思路参考野生学长Orime 的[《ChatGPT Dot 五种超绝用法》](https://www.bilibili.com/video/BV1GY2kzCE6g/)。ChatGPT 与 Codex 为运行环境，示例使用虚构数据。
