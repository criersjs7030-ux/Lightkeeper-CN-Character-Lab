# Lightkeeper CN Character Lab

[中文说明](README.zh-CN.md) · [Project Lightkeeper](https://github.com/KIexster/Project-Lightkeeper) · [Upstream revision](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f)

These are the **four separate experiments** behind my Sjur Eido, Osiris, Antonio and TDB114 tests on the Chinese client. Thanks to the Project Lightkeeper contributors for making these experiments possible.

| Profile | Where to start | What still needs work |
| --- | --- | --- |
| [Sjur Eido · h314](profiles/h314) | [Bow marks, armor, mastery and Super](profiles/h314/server/sjur.py), [hit and cooldown tests](profiles/h314/test_skill_loop.py) | Separate session. Damage, energy gains and the mark-to-armor link are estimates. Only the first mastery level has local behavior. |
| [Osiris · h113](profiles/h113) | [Q/V branches and Super](profiles/h113/server/osiris.py), [effects and precision hits](profiles/h113/server/osiris_effects.py), [client feedback](profiles/h113/server/osiris_native.py) | Separate session. Some targeting, damage, healing, timing and effect choices are estimates. The optional relic panel is a Windows overlay. |
| [Antonio · h111](profiles/h111) | [Energy, construct, recall, invasion and detonation](profiles/h111/server/antonio.py) | Separate session. Energy changes, stack behavior and damage are experimental. A proxy represents the construct. |
| [TDB114 · h114](profiles/tdb114) | [Roster filter](profiles/tdb114/integration.patch) and [test entry point](profiles/tdb114/run.py) | The existing client entry can appear. Switching away can leave it unselectable. This profile adds no replacement ability logic. |

Each profile has its own test session. Roster switching, progression and parts of the skill interactions are still incomplete. The server rules are local interpretations.

## Sjur Eido on the practice range

Try **Q → normal bow shot → V → V → F → fire**. Keep the same target for Q and the normal shot.

- Q marks targets for 10 seconds. In this build a normal bow hit on a marked target adds a separate 75 damage at mastery level one and grants an armor charge if the extra skill is off cooldown. The character's passive meter holds 400 energy. At full energy, the next normal bow hit spends it for bonus damage and healing.
- When charged, the first V uses the extra armor skill (1243). A second V can use the regular skill (1222) if ready. Each has a 12-second cooldown. The CN client selected the extra skill first even when both were ready.
- F activates the Super for 10 seconds. Hold the fire button and release it to shoot. Each arrow can hit both targets. A second report for the same target and shot adds no damage.

In a two-target CN test, four Super shots each hit both targets once. The ordinary bow returned after the Super ended. Damage values, charge thresholds and bonus triggers still need independent confirmation. Higher mastery levels and the full trait set remain unfinished.

Use **T** to switch to third person on the PC layout. The showcase was recorded in a separate session with three practice targets and the temporary skill tips hidden. The public profile keeps the two-target range and the tips for testing.

## Check the code

You can run six synthetic checks with Python alone. I used Python 3.14. No client or account is needed.

```sh
python -I -B check.py
```

For the patch and roster checks across all four profiles, use Git and a clean upstream checkout. Run these commands from this repository. The checkout and output in this example are separate sibling directories.

```sh
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-base
git -C ../lk-base switch --detach 89713ed4c9ac79c00bde8b266a0b4f3935de156f
python -I -B check.py --server ../lk-base/server
python -I -B prepare.py h314 ../lk-base/server ../lk-tests/local/h314/skill_loop
python -I -B prepare.py h113 ../lk-base/server ../lk-tests/local/h113/skill_loop
python -I -B prepare.py h111 ../lk-base/server ../lk-tests/local/h111/skill_loop
python -I -B prepare.py tdb114 ../lk-base/server ../lk-tests/local/tdb114/native
```

`prepare.py` checks the six affected upstream files, copies Python sources, applies **one** profile's patch, and refuses to overwrite an existing output. The h111 and h113 profiles each retain h114 in their test roster. The h314 profile adds only Sjur to the normal roster filter. All four profiles change that filter. Do not stack the patches or apply them to your normal save installation.

## What's needed for integration

This repository ships source only. **No APK, client libraries, assets, game tables, saves, logs or compiled binaries are included.** The preparation step does not fetch them.

- The three `test_skill_loop.py` suites use synthetic events and temporary databases. Supply your own matching server tables under the prepared profile's `runtime/tables/`. I tested with a local `runtime/rpc_names.json` as well. Run `python -I -B test_skill_loop.py` **from that prepared directory**. A private trace replay was excluded.
- The CN experiments require corresponding records in `RoleData`, `ReliquaryData` and `SkillLite/SkillInfo`, with matching weapons and transformation data. For h111, h113 and h314 the test client also needed matching versions of all three client tables. A stock installation may lack them. Server patches cannot supply missing client data.
- The included Windows `run.py` files document the original test setup. They expect a separate working CN environment at the example `lk-tests/` root, with `build/loader/drloader.exe`, `toolchain/`, `dump/` and a disposable profile runtime. Use a test character past the tutorial. The original sessions used a private `runtime/probe.json` and a separate `restore/probe.json` for training or verification. Verification options can replace their own test files.
- Sjur starts in the field with `python -I -B run.py`. Add `--range314` for two stationary targets. The range has its own `runtime/training.json`. The launcher initializes a missing test save from your `restore/probe.json` and keeps existing saves.
- Osiris uses `--range113` for the range. Antonio needs `--active111` (add `--range111` for the range). Without the role flag its launcher defaults to Wolf. TDB114 selects 114 at startup.
- The optional [WPF panel](profiles/h113/Relic113.cs) builds with [build-panel.ps1](profiles/h113/build-panel.ps1) on Windows with .NET Framework 4.x. The launcher skips it without a local `relic113.json`. For the input format see the `Entry` fields and `sections` in the C# source.

## Verification and credits

Against the pinned base, all four prepared server trees matched the original local test sources after newline normalization. The roster check passed for each. With local data, 24 Sjur Eido, 21 Antonio and 39 Osiris integration tests passed. These checks exercise the local implementation. The former live server behavior remains unverified. The Windows panel was compiled separately. No full game session is needed for the synthetic checks.

Contributions that isolate a reproducible behavior are welcome. Please include the profile, revision, input sequence and expected vs observed behavior. Keep client data, personal saves and raw logs out of issues and pull requests.

Unofficial community experiments. The upstream code is credited in [NOTICE.md](NOTICE.md). The profile changes, packaging and tests are distributed under [GNU AGPL v3 only](LICENSE) with the same additional permission. Game content belongs to its respective owners. No affiliation with or endorsement by NetEase or Bungie.
