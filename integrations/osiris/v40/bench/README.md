# Osiris V40 single-target benchmark

[中文](#中文) · [Reference results](reference.csv) · [Combat source](../combat)

This offline test replays both rotations through the V40 combat modules and the Wolfpack training counter. It uses a synthetic character, simulated clock and fixed sequence of successful hits. The numbers describe the lab build with matching CN tables. Actual play varies with aim, movement, collision timing and the instant you press F a second time.

| Rotation | Second F at | 30 s DPS at T6, one F | 30 s DPS at T6, two F presses | Gain |
|---|---:|---:|---:|---:|
| QQ → F, Dawn | 12.780 s | 2,112,147 | 2,407,644 | 13.99% |
| QV → F, Eye | 7.710 s | 2,181,518 | 2,441,414 | 11.91% |
| VV → VQ → Dawn | 15.869 s | 2,278,070 | 2,609,027 | 14.53% |
| VV → VQ → Eye | 10.799 s | 2,211,492 | 2,486,528 | 12.44% |

## Reproduce

From the V40 directory, prepare a fresh `play_avatar16` directory with [combat/prepare.py](../combat/prepare.py). Use your own matching CN tables. No login, save, character model, network connection or running client is needed. The scripts were tested with Python 3.14.

```powershell
python -I -B -X utf8 bench/run40.py ../play_avatar16 --tables ../cn-tables
python -I -B -X utf8 bench/run40.py ../play_avatar16 --tables ../cn-tables --fine --csv results.csv
```

Omit `--tables` if the data is already under `play_avatar16/runtime/tables`. The runner verifies the prepared Python files against the source manifest, stages a temporary copy for the simulation, and constructs gear in memory with [gear.py](../practice/gear.py). The optional CSV must be a new file outside the profile and tables. Each row includes DPS, total damage, number of hits, number of shots, and percentage shares by damage source. The checked-in reference contains aggregates only.

## What the test checks

- Each route starts at full energy against one stationary level 50 Captain at 7.4 m, locked to 5,000,000 HP. All shots land on a precision spot. The team is level 120, with prime and mastery rank 5, three traits, and level 18 skills. The two weapons are `aw05a02` and `aw03a04`, both level 120 with five stars and three level 16 modules. Artifacts 305017 and 406017 are level 100, rank 5.
- Dawn uses [recorded contact intervals](timing.py) for the phoenix and 12 sword strikes, rising to 18 at T5. Firearms resume after a 350 ms recovery. Eye casts the ring, fires the linear fusion rifle, and weaves in QV after landing before switching to the primary when heavy ammo runs out.
- Each route runs at T0 through T6, then again at T6 with a second F. Timing starts on the first input. VV and VQ cost 3.089 s up front. `w10` and `w30` begin there, while `afterF` covers ten seconds from the first F. Each interval excludes its end.
- Both the default 20 ms simulation step and `--fine` at 10 ms check 32 rotations, 5,383 damage entries and 96 DPS windows. The original actions and non-echo hits must match from T5 to T6. Each echo must pay half of its original hit after four seconds, within one simulation step. Each Dawn echo copies eight sword hits plus eight resonance hits. Each Eye echo copies ten shots plus ten marks. These timings yield 72 echo entries across the four rotations. This checks combat accounting only. It cannot test camera placement or the visibility of the gold effects.

## 中文

这是 V40 狼群靶场的离线结算复测。用 [combat/prepare.py](../combat/prepare.py) 生成独立测试目录，再按上面的命令指定国服表目录即可。配装在内存中构造，无需存档、账号或游戏客户端。可选的 `--csv` 输出各类伤害的占比，须指定测试目录和表目录之外的新文件。

表中四行分别为黎明神剑、荷鲁斯之眼直接起手，以及先放 VV 和 VQ 再走这两条路线。双增益起手花掉的 3.089 秒也算在前 10 秒和 30 秒里。`afterF` 单独计算首次按 F 后的 10 秒。静止队长距角色 7.4 米，所有枪击都精准命中。结果仅适用于这套靶场条件。

每条路线分别测试零至六命，再加一次六命二次按 F 的对照。两种步长分别核对 32 局、5,383 笔伤害和 96 个统计窗口。分身共复现 72 笔伤害，每笔均为原伤害的一半，延迟 4 秒，容差为一个模拟步长。此测试不判断金色特效或分身模型是否正常显示。
