# Eye of Horus · 荷鲁斯之眼

**Legacy design 107.** This separate combat profile explores the airborne precision loop described in early 101/107 material. It uses h113 as its host. The original character attribution and coefficients remain uncertain. The [regular h113 profile](../h113) and [V12 integration](../../integrations/osiris/v12) remain separate.

## Try it

Follow the [source and runtime setup](../../README.md#check-the-code). From the repository root, assemble this profile into an unused test folder.

```text
python -I -B prepare.py horus107 ../lk-base/server ../lk-tests/local/horus107/skill_loop
```

Use your own CN data, including h113, relic 113 and skill rows 813, 2208, 2207, 1845 and 1848. Supply a separate disposable h113 test save in `restore/probe.json` inside the new folder. Keep the other profile's saves in their original directories. The following commands run in the prepared `skill_loop` folder.

```text
python -I -B test_skill_loop.py
python -I -B run.py --range107
```

| Input | What to look for |
| --- | --- |
| F → jump → Q → shoot | F gives airborne shots precision damage and reloads from reserves. Eight airborne precision hits grant 40 energy. |
| V near both targets | A ground impact consumes up to 40 energy. At 40 the radius grows from 3 to 5 m. A hit above ground can produce a single explosion. |
| Q again while hovering | The dive spends up to 30 remaining energy on landing, healing 2 HP per point. Try this before V if energy is low. |

All numbers in [TUNE](server/horus.py) are experimental. The implementation uses existing CN actions and English combat prompts. It has no independent mastery upgrade, recoil reduction, extra hover speed, custom renderer or new roster slot. Hitting slopes or walls can lead to the wrong impact type. The [seven simulated combat tests](test_skill_loop.py) use local tables and run without opening a game window.

## 中文

本目录归入旧方案。107 这套空中精准玩法借用 h113 出战，原角色归属和数值未得到证实。按[仓库准备步骤](../../README.zh-CN.md)提供自己的国服数据和独立测试档，再按上面的命令启动。请将本档与焚禁版、V12 的存档分开。

先按 F，再跳起按 Q 滞空。空中枪击可按精准结算，消耗备弹自动装填。普通精准命中八次可攒 40 点。接 V 可把火圈从 3 米扩大到 5 米。想测试回血，先保留能量，滞空中再按 Q 俯冲，落地才会消耗能量并治疗。所有数值均为实验设定。

目前没有独立武器精通升级、后坐力减免、额外滞空移速、专属模型或新角色栏位。坡面及墙体的爆炸判定可能有偏差。
