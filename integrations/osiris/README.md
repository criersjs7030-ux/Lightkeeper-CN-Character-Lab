# Osiris · Model and native roster

[中文](#中文) · [Lab home](../../README.md) · [Controls](../../README.md#osiris-on-the-practice-range)

## [V40 · Time Echo](v40/)

[English skill cards, six talents and level values](v40/locale/Skills.md) · [Practice setup](v40/practice/) · [Gold wave renderer](v40/render/) · [Benchmark](v40/bench/)

V40 uses separate roster entries on a compatible CN practice host. Empowered QQ selects Daybreak. Empowered QV selects Eye of Horus. Press F again at talent 6 to summon the echo. Select English or Chinese at launch. V12 remains available for comparison.

## [Play the V12 practice build](v12)

For the in-game experience, [build the standalone preview](../../profiles/h113/preview) first. Then follow the **[V12 guide](v12)** for the practice server, PC renderer, portrait, relic panel and progression. V12 uses the star next to the name in Characters → Overview to switch between Osiris and Tan-2. Both keep their own equipment and relic levels in a single practice session.

| Explore the implementation | What to look for |
| --- | --- |
| [Model conversion](../../profiles/h113/model_build) · [Idle and materials](../../profiles/h113/presentation) · [V12 renderer](v12/model) | Feather movement and a palm crystal that breaks into 144 fragments |
| [V12 UI](v12/ui) · [Star switch](v12/server/panel10.py) | Custom portrait, name and relic details on the shared native card |
| [Progression](v12/server/growth.py) · [Regression tests](v12/test_server.py) | Change Osiris's Q from level 3 to 4. Tan-2 should still have level 1. |
| [Phoenix](v12/server/phoenix_radius.py) · [Summon contracts](v12/server/summons.py) | Per-target hit intervals and artifact bonuses |

The earlier [roster experiment](../../profiles/h113/roster) and [model-only renderer](../../profiles/h113/lightkeeper) are still available for comparisons. They lack the V12 interface. Keep each build in its own directory.

## 中文

**[V40 时间分身](v40/README.zh-CN.md)** 支持独立角色栏、双超能和原生中英文技能说明。满命时在超能期间再次按 F 即可召唤分身。需要适配的国服靶场宿主。[英文技能和天赋](v40/locale/Skills.md) · [双路线基准](v40/bench/)

### 旧版 V12

先完成[独立模型预览](../../profiles/h113/preview)，再按 **[V12 安装指南](v12/README.zh-CN.md)** 准备靶场服务端和 PC 渲染组件。进入角色总览后，点击名字旁的星标即可在奥西里斯和谭 2 号之间来回切换。两人共用一个原生栏位，各自保存装备和遗物等级。

- [模型展示](v12/model)包含羽毛飘动和掌心晶体解离成 144 片的待机动作。
- [界面](v12/ui)和[切换逻辑](v12/server/panel10.py)负责头像、名字、遗物说明与当前角色归属。
- [养成](v12/server/growth.py)与[回归测试](v12/test_server.py)可以验证奥西里斯 Q 从 3 级升到 4 级后，谭 2 号的 Q 仍为 1 级。
- [火凤](v12/server/phoenix_radius.py)按目标分别计时，[召唤物结算](v12/server/summons.py)处理神器加成。

另保留[旧版切换实验](../../profiles/h113/roster)与[旧版渲染组件](../../profiles/h113/lightkeeper)供比较。旧版不含 V12 的界面，请分目录安装。
