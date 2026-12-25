# 国服四角色测试代码

[English](README.md) · [上游项目](https://github.com/KIexster/Project-Lightkeeper) · [对应版本 89713ed](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f)

这里分享我在《命运：群星》国服做的四份独立实验。感谢 Project Lightkeeper 开发者提供基础项目。

| 角色 | 主要代码 | 已知限制 |
| --- | --- | --- |
| 苏尔·艾朵 h314 | [弓箭标记、装甲、精通和超能](profiles/h314/server/sjur.py)、[命中与冷却测试](profiles/h314/test_skill_loop.py) | 单独启动。伤害、回能和标记触发装甲充能的条件为本地推测。武器精通只实现了一级。 |
| 奥西里斯 h113 | [Q/V 组合与超能](profiles/h113/server/osiris.py)、[精准命中与结算](profiles/h113/server/osiris_effects.py)、[客户端反馈](profiles/h113/server/osiris_native.py) | 单独启动。索敌、伤害、治疗、时长和部分表现按本地规则补齐，遗物页是可选的 Windows 浮层。 |
| 安东尼奥 h111 | [滋养、造物、召回、侵入与引爆](profiles/h111/server/antonio.py) | 单独启动。能量变化、层数消耗和伤害有推测成分，造物使用替代物显示。 |
| TDB114 h114 | [角色筛选改动](profiles/tdb114/integration.patch)、[启动入口](profiles/tdb114/run.py) | 使用国服现有条目。切换到其他角色后可能切不回来，没有另写一套技能。 |

目前四者都无法保证在原生角色栏里自由切换。技能联动、数值和养成仍有缺口。仓库只提供源码，不包含 APK、资源、游戏表格、游戏程序、日志或存档。

## 苏尔·艾朵的靶场操作

按 **Q → 普通弓射击 → V → V → F → 射击**。Q 和普通箭要打中同一目标。

- Q 挂上 10 秒的猎杀标记。当前测试版中，普通弓命中标记目标可触发一级精通「人枪合一」，追加一段 75 点伤害。额外装甲冷却完毕时，命中还会积累装甲充能。被动条上限为 400，充满后下一次普通弓命中会消耗能量，追加伤害并恢复生命。
- 有充能时，国服客户端优先选择额外念力装甲（1243），即使基础装甲（1222）已经就绪。第一次 V 用掉充能后，如果基础装甲可用，再按 V 可继续叠加。两者分别冷却 12 秒。
- F 开启 10 秒的「怒翼审判」。按住射击键蓄力，松开发射。每箭可命中两个目标，同一箭对同一目标的重复命中报告只结算一次。

国服双靶实测中，四次超能射击每次都命中两个目标，超能结束后换回了普通弓。伤害数值、蓄力阈值和额外效果触发条件仍待核对。高等级精通和部分特性尚未实现。

PC 布局按 **T** 切换第三人称。演示视频单独用了三个靶子，并隐藏临时技能提示。仓库中的测试版本保留双靶和提示，方便核对技能联动。

## 验证方法

用 Python 运行 `python -I -B check.py`，可在没有游戏的情况下运行六项检查，覆盖苏尔的标记、装甲优先顺序和重复命中，以及安东尼奥和奥西里斯的技能切换。我使用 Python 3.14 测试。

要检验四份补丁和角色白名单，在本仓库根目录执行以下命令。需要 Git 和一个单独的上游副本。

```sh
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-base
git -C ../lk-base switch --detach 89713ed4c9ac79c00bde8b266a0b4f3935de156f
python -I -B check.py --server ../lk-base/server
python -I -B prepare.py h314 ../lk-base/server ../lk-tests/local/h314/skill_loop
python -I -B prepare.py h113 ../lk-base/server ../lk-tests/local/h113/skill_loop
python -I -B prepare.py h111 ../lk-base/server ../lk-tests/local/h111/skill_loop
python -I -B prepare.py tdb114 ../lk-base/server ../lk-tests/local/tdb114/native
```

`prepare.py` 核对涉及的六个上游文件，复制 Python 源码，应用单个角色补丁。已有的输出目录不会被覆盖。四份补丁都修改角色筛选。安东尼奥和奥西里斯的版本还保留了 h114，苏尔的版本只额外放行 h314。请分目录使用，不要叠加，也不要覆盖日常存档所在的安装目录。

## 数据依赖和实测范围

- 三份 `test_skill_loop.py` 使用模拟输入与临时数据库。需要自备对应的 `runtime/tables/`，测试时还有本地 `runtime/rpc_names.json`。在生成的角色目录中运行 `python -I -B test_skill_loop.py`。公开版移除了一项依赖私人战斗日志的回放。
- 实机还需要国服的角色表、遗物表、技能表及匹配的武器和变身记录。h111、h113 和 h314 的测试客户端也必须具备相应的 `RoleData`、`ReliquaryData` 和 `SkillLite/SkillInfo`。普通客户端可能缺少这些数据，仅改服务端无法补足。
- 原有 `run.py` 保留作 Windows 启动参考。示例中的 `lk-tests/` 需另有可用的国服环境，包括 `build/loader/drloader.exe`、`toolchain/`、`dump/`。各角色另需自己的运行目录、已过教学的独立测试档 `runtime/probe.json` 和靶场或验证用的 `restore/probe.json`。验证参数会重置对应测试文件。
- 苏尔用 `python -I -B run.py` 进入野外，加 `--range314` 进入双靶靶场。靶场单独使用 `runtime/training.json`。如果对应的测试档不存在，启动器会从本机的 `restore/probe.json` 初始化。已有存档会保留。
- 安东尼奥使用 `--active111`，靶场另加 `--range111`。不指定角色会用狼。奥西里斯靶场用 `--range113`。TDB114 启动时默认选择 114。
- 奥西里斯的[浮层源码](profiles/h113/Relic113.cs)可在装有 .NET Framework 4.x 的 Windows 上用同目录的 `build-panel.ps1` 编译。没有自己准备的 `relic113.json` 时启动器会跳过浮层，字段和条目编号见 C# 源码的 `Entry` 和 `sections`。

四套补丁还原出的服务端 Python 源码与本地测试版逐文件一致，比较时统一了换行。四套白名单检查通过。使用本地数据时，苏尔·艾朵通过 24 项集成测试，安东尼奥通过 21 项，奥西里斯通过 39 项。浮层源码已单独验证编译。这些结果只能验证当前实现，无法证明与原服完全一致。

欢迎提供角色、版本、按键顺序、预期和实际结果。请勿上传客户端文件、个人存档或原始日志。

本项目为非官方社区实验。上游署名及附加许可见 [NOTICE.md](NOTICE.md)。补丁、整理工具和测试沿用 [GNU AGPL v3](LICENSE) 及同一附加许可。游戏内容归相应权利人所有。
