# 203 · Flamefront / 烈焰之锋

An unreleased axe kit. Saladin is a candidate. The reference NPC and the playable a1003 Titan are separate entities. Dedicated icon records exist. The HUD still uses the borrowed actions.

## Controls

Q sends a burning wave. Use V to slam the lead target and splash its neighbor. Start F near both targets. Hold fire to spin and drain energy faster. Try the incoming-fire option to see projectile mitigation and temporary shields.

In a two-target run the first Q caused 517.5 plus four burn ticks. V dealt 600 twice to the primary and 600 to its neighbor. During F one incoming round fell from 30.55 to 18.33 before the temporary shield absorbed it. These are measurements of the local prototype. The original coefficients are unknown.

The test grants the caster the trail bonus. The vortex does not implement aim-controlled flight. Native player body a403 could not be displayed. Axe materials, multiplayer shields and team movement bonuses remain incomplete.

## Run in a separate profile

[Follow the CN setup instructions](../../README.md#check-the-code). From the repository root, prepare a fresh directory with the pinned upstream source.

```text
python -I -B prepare.py axe203 ../lk-base/server ../lk-tests/local/axe203/skill_loop
```

Supply your own compatible CN runtime tables and a disposable single-avatar `restore/probe.json` with role `h212`. This is a host slot for testing. Keep each profile in its own directory. Only use a spare practice save. The role menu can still show host details. Independent progression and a dedicated five-level weapon mastery have not been established.

From the prepared folder run `python -I -B test_skill_loop.py` with your own tables, then `python -I -B run.py --range203`. Add `--incoming` to allow one target to shoot. The launcher initializes a missing `runtime/training.json` from the local seed and preserves existing practice saves.

[Combat source](server/axe.py) · [Session tests](test_skill_loop.py) · [Standalone rules tests](test_rules.py)

## 中文说明

未上线战斧方案。萨拉丁是候选，右侧是剧情 NPC，实际操控的是 a1003。原表有独立图标键，战斗界面仍会显示借用动作的图标。Q 留火带，V 跳劈并引爆，F 生成近身漩涡。按住攻击会增加耗能。单人测试将火带增伤也给施放者。未实现按视角升降、队伍移速和共享盾。

按[国服环境说明](../../README.zh-CN.md)准备独立目录和自己的国服数据。测试档借用 h212，只在各自的目录内读写。数值来自本地实验，原文未留下完整倍率。没有确认这套方案有独立的五级武器精通。角色栏仍可能显示承载角色的信息，请勿用于正式养成。
