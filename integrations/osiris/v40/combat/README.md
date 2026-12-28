# Osiris V40 practice server

[V40 overview](../README.md) · [Lab home](../../../../README.md)

Use a fresh **CN practice profile**. This source release includes the local combat rules, roster and relic data builders, HUD clocks, draw and appearance logic, and Wolf Pack range integration. The balance values and dual Super design are experiments by the lab.

## Prepare a clean copy

Use Git and Python 3.12 or later. Run from the lab root with the full V40 source directory present, including `ui/` and `locale/`. The server base is [Project Lightkeeper 89713ed](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f). The published integration patch expects the original Python files at that revision.

~~~powershell
$c = "integrations/osiris/v40/combat"
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-src
git -C ../lk-src worktree add --detach ../lk-server 89713ed4c9ac79c00bde8b266a0b4f3935de156f
python -I -B -X utf8 "$c/prepare.py" ../lk-server/server ../FreshRoot/local/roster113/play_avatar16
~~~

Skip the two Git commands if the clean checkout already exists. Preparation verifies 29 upstream source files, applies changes to 13 in a temporary directory, and checks the resulting sources. The full distribution contributes 44 server modules and 3 English presentation modules. The resulting profile has a `server_hand23/` directory with 76 Python files, an empty `runtime/` and an empty `restore/`. The profile guard requires the final directory name `play_avatar16`. Preparation refuses existing destinations.

### Local prerequisites for play

| Input relative to `play_avatar16/` | Purpose |
| --- | --- |
| `runtime/tables/` | Matching CN tables, including the unmodified h104 and development h113 records |
| `server_hand23/TrainingGround.json` | Your local CN range level with its `Entities` map. The V40 level reader looks beside `strikes.py`. |
| Compatible CN host row adapter | The host supplies the existing `hotfix.rows(rows)` and `hotfix.send(session, batch, entity_id)` interface for native roster and UI presentation. Its implementation is external to this release. |
| PC practice host, renderer and disposable profile | Follow the [V40 setup guide](../README.md). The server module by itself does not open a client or supply a model. |

Keep all personal, runtime and game files local. The server's practice listener is restricted to numeric loopback addresses. The two permitted practice save names are `runtime/training_hand23.json` and `runtime/training_hand23_growth.json`. Each must be a separate file.

## Run the tests

The first two commands run 14 synthetic tests of the visual clock, sword flights, targeting and impact receipts. Neither requires game assets or a running client.

~~~powershell
python -I -B -X utf8 "$c/test_pulse.py" -q
python -I -B -X utf8 "$c/test_wave.py" -q
~~~

For 16 additional tests per language, supply the clean server and your read-only CN table directory. The harness creates a fresh temporary profile and replaces the network, targets, inventory persistence, time source and presentation transport with test fixtures. It checks real combat modules and their UI data, including the shared Super row, all 27 skill cards, 23 glossary entries, nine status entries, the Osiris role and Sagira. It cannot verify live rendering or line wrapping.

~~~powershell
python -I -B -X utf8 "$c/test_combat.py" ../lk-server/server ../FreshRoot/local/roster113/play_avatar16/runtime/tables --lang cn
python -I -B -X utf8 "$c/test_combat.py" ../lk-server/server ../FreshRoot/local/roster113/play_avatar16/runtime/tables --lang en
~~~

## How the PC host and combat module interact

Enable `H113_TALENTS40=1` before importing the server. Select `H113_LANG=en` or `H113_LANG=cn` at startup. Changing the presentation language leaves skill IDs, damage formulas, upgrade ownership and timings intact. The client still uses its CN resources for unrelated menus.

1. An empowered QQ or QV selects Daybreak or Eye of Horus for eight seconds. Both routes spend the same Super meter. [enhanced27.py](server/enhanced27.py) and [route_feed28.py](server/route_feed28.py) own the branch and HUD countdown.
2. At talent six, press F again after landing attacks. [echo_input40.py](server/echo_input40.py) accepts one fresh request for the active form. [echo40.py](server/echo40.py) freezes the preceding four seconds of eligible, settled hits. Each replays four seconds after its original hit for 50% of the original damage. Daybreak copies blade hits and Solar Resonance. Eye of Horus copies weapon hits and weak-point breaks. Replays cannot trigger another replay.
3. [motion40.py](server/motion40.py) sends cosmetic timings to the renderer. The optional preview describes a sword flight up to 290 ms before the expected contact. Target validation runs again at settlement. Changing targets, a late frame or the end of the visible four-second echo can affect the last visual pulse independently of credited damage.

| Runtime file | Direction | Contract |
| --- | --- | --- |
| `route28.bin` | Server to HUD | 32 bytes. Current route, active flag and monotonic timing. |
| `eye29.intent` | Local PC input to server | 32 bytes. F input and its current route timing. Contains no damage or target selection. |
| `pose40.bin` | Server to renderer | 16-byte header, optional 24-byte impact record, optional 24-byte sword preview. The preview never awards damage. |

These clocks belong to one disposable session. Avoid copying them between profiles. For the renderer and English source files, see [render](../render), [ui](../ui) and [locale](../locale).
