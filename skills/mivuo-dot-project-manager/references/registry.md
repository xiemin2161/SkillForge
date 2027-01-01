# 状态和可移植验证

登记由主 Dot 在一个明确选定的、用户授权的私有可持久存储中集中维护；不要把真实设备名、环境标识、路径或任务记录提交到公开仓库。只有单一协调者可以写登记；其他代理回传证据。每次变更先核旧版本，以原子替换或宿主存储的版本比较更新，失败不宣称保存。不存在持久能力时仅临时工作并明示。

scripts/registry.py 是纯本地 Python 3.10+ 的只读状态校验和生效计划计算器，不连接设备、执行代码、修改目录、设置权限或启动代理；实际宿主操作由 Dot 完成。以下是完全虚构的登记初始例子，需替换为实际获准信息，禁止照抄为真实身份。

```json
{"schema":1,"enabled":true,"devices":[{"id":"dev-a","name":"示例电脑","environment_id":"example-environment","hostname":"example-host","default_mode":"native","approved_projects":["p-a"]}],"projects":[{"id":"p-a","name":"示例项目","device_id":"dev-a","root":"/example/work/app","mode":null,"paused":false,"pending":false}]}
```

`approved_projects` 仅表示用户已明确允许该项目跟随设备默认，`mode` 为 null（继承）、native、codex、off。新增项目 mode=off 且不列入 approved_projects，直到明确批准。pending 表示在途交接未确认，生效状态为等待。具体项目开发授权/发布权限另外核验；登记不能证明设备在线或授权还有效。

命令（在能够读取登记的执行环境中运行）：

```sh
python3 -B scripts/registry.py validate registry.json
python3 -B scripts/registry.py effective registry.json
python3 -B scripts/registry.py plan registry.json --device dev-a --mode native
python3 -B scripts/registry.py plan registry.json --project p-a --mode codex
```

plan 仅列出用户拟选择的项目及原模式覆盖，非写操作。设备计划含已登记项目，保留具体项目 override，新增旧未授权项目只在用户确认后加入 approved_projects；项目计划不变更设备默认。注册重复ID、同一设备重复根路径、环境重复、未知项目或设备必须拒绝。每次运行前核对真实设备身份、目录 canonical 路径与允许范围，拒绝路径穿越/危险符号链接；脚本本身不接触远端目录。

模型选择单独记录为私有配置：默认完整模型ID、完整思考档、验证时间、实际原生任务/回执ID、候选排序依据；项目锁定优先。记录未知字段为未验证，不凭模拟示例生成实际回执。编排器只保存真实经过验证的配置。
