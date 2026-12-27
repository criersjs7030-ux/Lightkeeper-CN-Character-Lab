# Tariq · Solar energy and weapon mastery

[中文说明](README.zh-CN.md) · [Character Lab](../../README.md) · [Passive](server/cn_tarik.py) · [Mastery](server/cn_tarik_mastery.py) · [Server changes](integration.patch)

Tariq (`h311`) is a released character. This patch uses his existing roster entry, relic levels and mastery ranks. It adds the Solar meter and connects confirmed damage to the passive and the returning blades. No character unlock, weapon balance change or test loadout is included.

## What the CN range showed

On one target, a sidearm round can earn **1.5**, **3** or **4.5**. The bullet, the mastery explosion and a howl triggered by hitting a marked enemy can each contribute 1.5. Every target that takes damage counts separately.

| Observation | Energy gained |
| --- | ---: |
| Five shots into empty space | 0 |
| Ten sidearm hits, no mastery explosion | 15 (204 → 219) |
| Four shots after the blades returned, bullet and explosion both landed | 12 (219 → 231) |
| Four ground shots, only the mastery splash landed | 6 (9 → 15) |
| Four shots into a marked enemy about one second apart | 18 (4, 5, 4, 5 on the HUD) |
| Normal Q, then empowered Q in a separate trial | 3 for two hits, 9 for six |
| V with one explosion, or the main hit and all six splits | 1–2 or 10–11 on the HUD |
| One grenade launcher round, direct hit, splash or both on the same enemy | 3 |

The server keeps fractions. A full seven-hit V therefore grants 10.5. The observed precision damage differences did not change the sidearm energy rate. Each launcher round counts once per victim even if both impact and splash were reported. The exotic sidearm `aw07s02` follows the same direct-hit rule. Burn ticks and reloading grant no extra energy.

## Behavior and limits

- At 300 energy both abilities refresh. Using an empowered ability starts a 10-second window. The patch reads the damage and reload modifiers from the local tables.
- With mastery unlocked, returning blades enable the extra shot explosion for 10 seconds. From rank four a marked victim can trigger one howl per second. The howl and the explosion each pay per damaged enemy. A death-triggered howl grants no energy here because it was not measured separately.
- The 6 m mastery radius and the handling of simultaneous marks are implementation choices. The range-only fallback for missing split explosions requires a recorded contact and a valid endpoint. A matching native explosion and the fallback count once together.
- This release covers the tested sidearm, launcher, Q, V and mastery sources. It leaves the Super, melee energy, barrier behavior and individual exotic weapon perks outside its scope. The tests exercise server logic with synthetic events. They do not verify the client HUD or multiplayer.

## Reproduce the tests

Use Python 3.14, Git, a clean Project Lightkeeper checkout and your own matching CN tables. Tested with [b722968](https://github.com/KIexster/Project-Lightkeeper/commit/b722968647c259397db8bd25ccd582805e65c816) and [7ead239](https://github.com/KIexster/Project-Lightkeeper/commit/7ead2396b0e5a4250fde10d6107d0a1abc0ba5a8). The seven kit and roster profiles use a different base.

Run from the Lab root. Replace the last path with your own tables directory.

```sh
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-tariq-base
git -C ../lk-tariq-base switch --detach b722968647c259397db8bd25ccd582805e65c816
python -I -B mechanics/tarik/prepare.py ../lk-tariq-base ../lk-tariq-test
python -I -B mechanics/tarik/test_server.py ../lk-tariq-test ../private-cn/runtime/tables
```

[Preparation](prepare.py) checks the three affected source files and the upstream test helper. It creates a new server source directory and refuses an existing destination. [The tests](test_server.py) run the patched server's own handlers with a temporary database. No game window, account or existing save is needed. Keep local tables, logs and saves private.
