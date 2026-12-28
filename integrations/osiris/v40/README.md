# Osiris V40 · Time Echo

[中文说明](README.zh-CN.md) · [English relic cards and talents](locale/Skills.md) · [Single-target results](bench/) · [Previous V12 build](../v12/)

This CN practice build gives **Osiris and Tan-2 separate roster entries** on a compatible host. Osiris has one relic with two Supers. At talent 6, pressing **F a second time** summons a golden echo that repeats eligible attacks from the last four seconds. The echo deals half the original damage and can change targets.

V40 is a **source release for developers**. You can read the [English skill guide](locale/Skills.md), check both languages and test the replay logic in this repository. Playing it requires a separate Windows CN practice environment with a native row adapter and a Vulkan host wired to the V40 renderer and HUD. The V12 executable cannot provide these interfaces. This repository contains no game client, account, save, extracted tables, third-party character package or prebuilt executable.

## Two routes through the same relic

| Input | Test on a single target |
| --- | --- |
| Empowered **Q → Q**, then **F** within 8s | **Daybreak**. The Phoenix timer pauses. Attack in three-hit chains and watch for Solar Resonance. Q dashes and V dives. |
| Empowered **Q → V**, then **F** within 8s | **Eye of Horus**. Hit with the orb first. The weak point timer pauses and body shots can break the mark. Q dashes and V casts Fire Ring. |
| **V → Q** or **V → V** | Healing and overshield, or knockback, damage resistance and control immunity. These defensive casts do not select a Super. |
| **F** again during either Super at talent 6 | Attack before pressing F again. The echo can finish after the Super ends. The sword wave has an amber edge and gold filaments. Gunfire uses a narrower tracer. |

**English is the default in the V40 practice launcher.** Use `--lang cn` to keep Chinese. The [27 native cards](locale/Skills.md) cover the relic passive, both supers, five weapon mastery ranks, three traits, six talents and related abilities. [Talent details](locale/Skills.md#talents) and 23 custom glossary entries are also readable without the game. Shared system menus and built-in glossary entries use the host language. Switch language on the next launch without creating another save.

## Try the source without a client

Clone the whole lab. Run from the lab root with Python 3.12 or newer. The following checks require no account or game data.

~~~powershell
$v = "integrations/osiris/v40"
python -I -B -X utf8 "$v/locale/check.py"
python -I -B -X utf8 "$v/ui/check.py" --lang en --level 18 --prime 5 --show
python -I -B -X utf8 "$v/ui/check.py" --lang cn
python -I -B -X utf8 "$v/practice/test_practice.py"
python -I -B -X utf8 "$v/combat/test_pulse.py" -q
python -I -B -X utf8 "$v/combat/test_wave.py" -q
python -I -B -X utf8 "$v/render/check.py"
~~~

## Build a separate practice profile

1. Use the [combat instructions](combat/) to obtain the pinned [Project Lightkeeper server](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f). Use a new root. The directory names below are part of the host interface.
2. Prepare the server, then provide matching local CN runtime data and the dependencies in [practice](practice/). Use a disposable profile that has completed the tutorial.
3. Follow the [model builder](model/) to build the meshes from your own input files. Follow the [Vulkan renderer](render/) and [HUD adapter](ui/) guides to integrate the code with your host. Build the portrait from the V12 PNG using the x64 Visual Studio developer shell.
4. Create the full or progression profile, check the paths, then launch. Use `--growth` on both the seed and launch commands for progression. Generation refuses to overwrite an existing practice save.

~~~powershell
$v = "integrations/osiris/v40"
$p = "../FreshRoot/local/roster113/play_avatar16"
python -I -B -X utf8 "$v/combat/prepare.py" ../lk-server/server $p
# Supply the local runtime, host, model and probe as described above.
python -I -B -X utf8 "$v/practice/portrait.py" $p
python -I -B -X utf8 "$v/practice/seed.py" $p
python -I -B -X utf8 "$v/practice/run.py" $p --lang en --check
python -I -B -X utf8 "$v/practice/run.py" $p --lang en
~~~

## What was tested

The [simulator](bench/) compares 32 rotations across 96 windows with and without Time Echo. It uses a synthetic profile and local CN tables. The original hidden CN range runs confirmed gold sword waves, hip fire and aimed fire. A final hit at the four-second boundary can still lose its extra gold flash while damage registers. We also opened the English relic cards, the scrollable Super description and the sixth talent in a hidden CN practice session. Third-party host builds can differ in layout, timing and available assets.

Thanks to [Project Lightkeeper](https://github.com/KIexster/Project-Lightkeeper) and its contributors for the server, roster work and PC foundation. The Lab's combat rules, translations and balance are experimental fan work. See [credits and license](../../../NOTICE.md) and the [model guide](model/). Keep client data, personal saves and raw logs private.
