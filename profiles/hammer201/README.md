# 201 · Solar Hammer / 锻日之锤

[Legacy kits](../../README.md#legacy-kits) · [中文说明](#中文说明) · [Combat logic](server/hammer.py) · [Tests](test_skill_loop.py)

Try **Q → stand on the first sunspot → V → F → hold fire**. The first sunspot lets you see how healing offsets the health cost. Move away from the next one to see the cost on its own.

| Input | Local behavior |
| --- | --- |
| Q | Six flares advance until a target survives a hit. The remaining flares erupt at that point. |
| V | Spend 6% of maximum health per second, stopping the drain at 20%. Solar weapons and abilities gain 30% damage. Toggle off before or after the Super. |
| F and fire | Throw explosive hammers. Each hit scatters three damaging fragments. Successive throws can share a single input sequence. |
| Sunspots | Skill explosions leave burning patches. An injured player can consume a nearby patch to heal. Solar weapon kills during V also create patches. |

The three trait effects are built into these rules. The original numeric values and a separate weapon mastery are unconfirmed. This experiment borrows a210 and relic210. The older relic201 record shares the hammer mesh but failed to equip. The HUD uses existing action icons. The movement speed bonus and complete terrain collision are missing.

## Prepare and verify

Use a fresh directory and the [pinned server revision](../../README.md#check-the-code).

```text
python -I -B prepare.py hammer201 ../lk-base/server ../lk-tests/local/hammer201/skill_loop
```

Supply your own matching CN runtime tables and a disposable single-avatar `restore/probe.json` with role `h212`. The host slot is shared by several experiments, so keep their directories and saves separate. No native progression for 201 is included.

In the prepared directory, run `python -I -B test_skill_loop.py` for 12 simulation checks. On a configured Windows installation, run `python -I -B run.py --range201` for the two-target range. Add `--incoming` to let one target shoot.

In the local CN range, one held attack produced four throws. With V active, both targets took 1,105 per throw and the primary took three additional hits of 182 per throw. Solar weapon kills creating sunspots have simulation coverage only. All damage values are experimental.

## 中文说明

201 属于[旧方案](../../README.zh-CN.md#旧方案)。试试 Q 起手，站在脚下的太阳黑子上开 V，再按 F 变身并按住左键投锤。受伤时可吸收黑子回血。离开黑子就能看清流焰的持续扣血。

三项特性按常驻效果接入。能量守恒提供碎锤爆炸，剧烈氧化增加耀斑段数，高温反应使流焰期间的烈日武器击杀生成黑子。还没有找到这套方案的独立武器精通。流焰移速加成尚未实现。

公开版只含代码。请按上方命令在全新目录准备测试档，自备对应的国服数据和独立 h212 测试存档。借用凯斯恩外观和同网格的 relic210，图标仍跟随借用动作。数值为实验设定。实机已验证四次连投和十二次碎锤伤害，烈日武器击杀生成黑子仅经过模拟验证。
