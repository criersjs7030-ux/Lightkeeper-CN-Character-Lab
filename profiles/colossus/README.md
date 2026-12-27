# Colossus Wolf · 巨像狼

[中文说明](#中文说明) · [Combat logic](server/redwolf.py) · [Integration](integration.patch) · [Tests](test_skill_loop.py)

This profile starts Wolf in the Red Sea mission form `h30801`. The ranged form uses four floating cannons. The Super replaces them with a greatsword for about 15 seconds. Allow a second after arrival for the cannons to deploy.

| Input | Ranged | Super |
| --- | --- | --- |
| Hold fire | Continuous beam | Greatsword strikes |
| Q | Guard just before the boss's stomp or melee combo hits | Dash and break the barrier |
| F | Enter the Super at full energy. You start charged. | Wait for the cannons to return |

The range has two stationary targets. For a counterattack, use the separate M10 stage-two encounter. Q has three charges, recovering one every 7.5 seconds. A timed guard against attack 04 or 05 fills the Super. The boss's barrier retains its last point against beam fire. Strike or dash in the Super to break it.

## Prepare and check

Use the [pinned Project Lightkeeper server](../../README.md#check-the-code) and a new directory. Run this from the lab repository.

```text
python -I -B prepare.py colossus ../lk-base/server ../lk-tests/local/colossus/skill_loop
```

Inside the prepared directory, supply your matching CN `runtime/tables/` and `runtime/rpc_names.json`. Include the M10 stage-two prefab and the `MS_Centurion_M10_02`, `_04` and `_05` monster skills for the encounter. The tests use a temporary database and start no client.

```text
python -I -B test_skill_loop.py
```

To play, follow the [lab setup](../../README.md) for your own Windows build and CN client. Supply a disposable single-avatar `restore/probe.json` past the prologue. From the prepared directory choose one command.

```text
python -I -B run.py --range
python -I -B run.py --boss
```

The launcher copies the seed once per mode into `runtime/training.json` or `runtime/boss.json`. Keep this folder separate from your campaign. The original client supplies the model, effects and animations. The trial label may remain. This profile omits the complete mission, F8 switching and permanent character progression.

The 1.2-second guard, beam energy gain (+8 per damaging hit), damage, barrier and incoming damage reduction are local estimates. The older server uses its own boss AI. The black hole attack (02) has no direct damage frames in this version. Checks cover simulated events and server state. Client rendering on this revision is unverified.

## 中文说明

巨像狼使用红海任务形态 `h30801`，与普通狼和旧方案 h315 分开。进场约一秒后，四门浮游炮展开。按住左键持续射击，满能量时按 F 进入约 15 秒的巨剑形态。此时左键斩击，Q 突进，两种攻击都能破盾。

按上面的命令在新目录准备独立测试档，放入自己的国服运行表和 `runtime/rpc_names.json`。先在生成目录运行 `test_skill_loop.py`，测试使用临时数据库，不会启动客户端。实际游玩还需要自备 Windows 构建、国服客户端，以及已过序章、只有一个角色账号的临时测试档 `restore/probe.json`。请与主线存档分开存放。

| 入口 | 场景 | 单独保存 |
| --- | --- | --- |
| `--range` | 江石站双静止靶，适合检查浮游炮、巨剑及形态切换 | `runtime/training.json` |
| `--boss` | 红海 M10 布尔第二阶段，适合测试反击和破盾 | `runtime/boss.json` |

远程 Q 可储存三次，每 7.5 秒恢复一次。等布尔的范围击或连击即将命中时按 Q，成功格挡可充满超能。光束只能把盾打到 1 点。建议入场先开超能破盾，再回到远程练反击。首领需要本地表中的二阶段实体和 02、04、05 三个攻击配置。

格挡窗口 1.2 秒、光束每次实际扣血回 8 点、伤害、护盾和减伤均为本地试算。旧版服务端沿用自己的首领行为，02 黑洞缺少直接伤害帧。此处只包含战斗练习，未包含完整剧情、F8 切换和独立养成，界面仍可能显示“试用”。已核对模拟事件和服务端状态，尚未在该固定版本上验证客户端画面。
