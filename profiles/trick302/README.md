# 302 · Trick Daggers / 诡术匕首

A very early Hunter design. The practice model is a310. We cannot confirm the original character or a complete set of usable HUD icons.

## Controls

Q creates a smoke cloud. Throw a V knife into it to ignite the cloud. Try a second knife immediately to confirm the burst was consumed. Keep both targets in view and press F to test tracking and repeat hits.

One Q covered two targets and returned 30% charge. V hit for 460 and both targets took 640 from ignition. F split ten blades evenly. Hits on each target rose from 330 to 567.6. These are measurements of the local prototype. The original coefficients are unknown.

Smoke uses a local radius and the volley selects targets in front. The smoke cue does not guarantee a complete vision block. Repeated hits increase damage per target. Overlapping clouds can each ignite once.

## Run in a separate profile

[Follow the CN setup instructions](../../README.md#check-the-code). From the repository root, prepare a fresh directory with the pinned upstream source.

```text
python -I -B prepare.py trick302 ../lk-base/server ../lk-tests/local/trick302/skill_loop
```

Supply your own compatible CN runtime tables and a disposable single-avatar `restore/probe.json` with role `h212`. This is a host slot for testing. Keep each profile in its own directory. Only use a spare practice save. The role menu can still show host details. Independent progression and a dedicated five-level weapon mastery have not been established.

From the prepared folder run `python -I -B test_skill_loop.py` with your own tables, then `python -I -B run.py --range302`. Add `--incoming` to allow one target to shoot. The launcher initializes a missing `runtime/training.json` from the local seed and preserves existing practice saves.

[Combat source](server/trick.py) · [Session tests](test_skill_loop.py)

## 中文说明

完成度非常低的旧猎人方案。Q 放烟尘，V 飞刀引爆，紧接着第二刀可验证烟尘只消耗一次。F 先锁定再投出十把追踪烈刃。同一目标连中时逐次增伤。多团烟尘可分别爆炸。角色归属、完整独立图标和遮蔽效果均未完全核实。

按[国服环境说明](../../README.zh-CN.md)准备独立目录和自己的国服数据。测试档借用 h212，只在各自的目录内读写。数值来自本地实验，原文未留下完整倍率。没有确认这套方案有独立的五级武器精通。角色栏仍可能显示承载角色的信息，请勿用于正式养成。
