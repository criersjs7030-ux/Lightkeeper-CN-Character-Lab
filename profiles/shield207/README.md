# 207 · Sentinel Shield / 哨兵圣盾

A very early shield design. The current Solar character numbered 207 has a different relic. This prototype uses a1303 and the existing 204 weapon. Dedicated HUD icons for the old kit remain unconfirmed.

## Controls

Press Q facing a shooter to block. V bashes and suppresses the primary. F enables a melee chain on left click, shield throws on V and guard on Q. Move close to a defeated enemy to collect shield energy.

Q blocked three frontal shots of 30.55. V hit each target for 780. A shield throw bounced between both targets for 820 each. These are measurements of the local prototype. The original coefficients are unknown.

The bash works from a standstill here. Ally damage behind the shield needs a team session. The first-person view uses a different effect to keep the camera clear. Only the first melee strike was counted in the original live runs. A regression test now covers later strikes in the same sequence.

## Run in a separate profile

[Follow the CN setup instructions](../../README.md#check-the-code). From the repository root, prepare a fresh directory with the pinned upstream source.

```text
python -I -B prepare.py shield207 ../lk-base/server ../lk-tests/local/shield207/skill_loop
```

Supply your own compatible CN runtime tables and a disposable single-avatar `restore/probe.json` with role `h212`. This is a host slot for testing. Keep each profile in its own directory. Only use a spare practice save. The role menu can still show host details. Independent progression and a dedicated five-level weapon mastery have not been established.

From the prepared folder run `python -I -B test_skill_loop.py` with your own tables, then `python -I -B run.py --range207`. Add `--incoming` to allow one target to shoot. The launcher initializes a missing `runtime/training.json` from the local seed and preserves existing practice saves.

[Combat source](server/shield.py) · [Session tests](test_skill_loop.py)

## 中文说明

完成度非常低的旧盾牌方案。用 Q 格挡正面子弹，V 盾击并压制目标。F 期间按左键突击、V 投盾、Q 开关盾牌。测试版允许原地盾击。队友增伤没有接入，完整独立图标尚未核实。近战第二、三段按照相同起手下的重复攻击事件修正，已通过模拟验证。

按[国服环境说明](../../README.zh-CN.md)准备独立目录和自己的国服数据。测试档借用 h212，只在各自的目录内读写。数值来自本地实验，原文未留下完整倍率。没有确认这套方案有独立的五级武器精通。角色栏仍可能显示承载角色的信息，请勿用于正式养成。
