# 303 · Golden Gun / 黄金枪

A legacy Hunter loadout using Jaren's a1803 model. Its rules are independent of the released 303 loadout.

## Controls

Shoot several rounds and press Q to reload from reserve. V sends scouts to mark nearby enemies. F grants six Golden Gun rounds. Hold fire and dodge with Q before the Super expires for an extra round and time.

The normal dodge loaded eight rounds. Six scouts dealt 155 each across two targets. Holding fire delivered four hits of 1,250. The Super dodge restored a round and extended the timer by 1.5 seconds. These are measurements of the local prototype. The original coefficients are unknown.

Scout targeting and mark bursts are simulated. The Super magazine has no separate HUD counter. Critical-health recovery, precision multipliers and kill refunds have simulation coverage. The released version's mastery is not attached.

## Run in a separate profile

[Follow the CN setup instructions](../../README.md#check-the-code). From the repository root, prepare a fresh directory with the pinned upstream source.

```text
python -I -B prepare.py gold303 ../lk-base/server ../lk-tests/local/gold303/skill_loop
```

Supply your own compatible CN runtime tables and a disposable single-avatar `restore/probe.json` with role `h212`. This is a host slot for testing. Keep each profile in its own directory. Only use a spare practice save. The role menu can still show host details. Independent progression and a dedicated five-level weapon mastery have not been established.

From the prepared folder run `python -I -B test_skill_loop.py` with your own tables, then `python -I -B run.py --range303`. Add `--incoming` to allow one target to shoot. The launcher initializes a missing `runtime/training.json` from the local seed and preserves existing practice saves.

[Combat source](server/gold.py) · [Session tests](test_skill_loop.py)

## 中文说明

旧版黄金枪。普通 Q 消耗备弹装填，V 在落点放出六只侦查蜂并标记目标。F 可按住射击，超能中 Q 回一发并延时。弹数由服务端记录，界面没有单独的弹数显示。重伤恢复、弱点倍率、击杀回弹与标记死亡爆炸只做了模拟验证。

按[国服环境说明](../../README.zh-CN.md)准备独立目录和自己的国服数据。测试档借用 h212，只在各自的目录内读写。数值来自本地实验，原文未留下完整倍率。没有确认这套方案有独立的五级武器精通。角色栏仍可能显示承载角色的信息，请勿用于正式养成。
