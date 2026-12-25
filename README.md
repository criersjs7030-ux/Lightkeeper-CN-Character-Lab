# Lightkeeper CN Character Lab

[中文说明](README.zh-CN.md) · [Project Lightkeeper](https://github.com/KIexster/Project-Lightkeeper) · [Upstream revision](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f)

These are the **three separate experiments** behind my Osiris, Antonio and TDB114 tests on the Chinese client. Thanks to the Project Lightkeeper contributors for making these experiments possible.

| Profile | Where to start | What still needs work |
| --- | --- | --- |
| [Osiris · h113](profiles/h113) | [Q/V branches and Super](profiles/h113/server/osiris.py), [effects and precision hits](profiles/h113/server/osiris_effects.py), [client feedback](profiles/h113/server/osiris_native.py) | Separate session. Some targeting, damage, healing, timing and effect choices are estimates. The optional relic panel is a Windows overlay. |
| [Antonio · h111](profiles/h111) | [Energy, construct, recall, invasion and detonation](profiles/h111/server/antonio.py) | Separate session. Energy changes, stack behavior and damage are experimental. A proxy represents the construct. |
| [TDB114 · h114](profiles/tdb114) | [Roster filter](profiles/tdb114/integration.patch) and [test entry point](profiles/tdb114/run.py) | The existing client entry can appear. Switching away can leave it unselectable. This profile adds no replacement ability logic. |

The patches reflect the tests, including their limitations. They do not turn the three characters into fully playable roster entries. The server behavior is a local interpretation. Official balance, complete combos and progression remain unverified.

## Check the code

You can run four synthetic checks with Python alone. I used Python 3.14. No client or account is needed.

```sh
python -I -B check.py
```

For all three patch and roster checks, use Git and a clean upstream checkout. Run these commands from this repository. The checkout and output in this example are separate sibling directories.

```sh
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-base
git -C ../lk-base switch --detach 89713ed4c9ac79c00bde8b266a0b4f3935de156f
python -I -B check.py --server ../lk-base/server
python -I -B prepare.py h113 ../lk-base/server ../lk-tests/local/h113/skill_loop
python -I -B prepare.py h111 ../lk-base/server ../lk-tests/local/h111/skill_loop
python -I -B prepare.py tdb114 ../lk-base/server ../lk-tests/local/tdb114/native
```

`prepare.py` checks the six affected upstream files, copies Python sources, applies **one** profile's patch, and refuses to overwrite an existing output. The h111 and h113 profiles each retain h114 in their test roster. All three touch the same filter. Do not stack the patches or apply them to your normal save installation.

## What's needed for integration

This repository ships source only. **No APK, client libraries, assets, game tables, saves, logs or compiled binaries are included.** The preparation step does not fetch them.

- The two `test_skill_loop.py` suites use synthetic events and temporary databases. Supply your own matching server tables under the prepared profile's `runtime/tables/`. I tested with a local `runtime/rpc_names.json` as well. Run `python -I -B test_skill_loop.py` **from that prepared directory**. A private trace replay was excluded.
- The CN experiments require corresponding records in `RoleData`, `ReliquaryData` and `SkillLite/SkillInfo`, with matching weapons and transformation data. For h111 and h113 the test client also needed matching versions of all three client tables. A stock installation may lack them. Server patches cannot supply missing client data.
- The included Windows `run.py` files document the original test setup. They expect a separate working CN environment at the example `lk-tests/` root, with `build/loader/drloader.exe`, `toolchain/`, `dump/` and a disposable profile runtime. Use a test character past the tutorial. The original sessions used a private `runtime/probe.json` and a separate `restore/probe.json` for training or verification. Verification options can replace their own test files.
- Osiris uses `--range113` for the range. Antonio needs `--active111` (add `--range111` for the range). Without the role flag its launcher defaults to Wolf. TDB114 selects 114 at startup.
- The optional [WPF panel](profiles/h113/Relic113.cs) builds with [build-panel.ps1](profiles/h113/build-panel.ps1) on Windows with .NET Framework 4.x. The launcher skips it without a local `relic113.json`. For the input format see the `Entry` fields and `sections` in the C# source.

## Verification and credits

Against the pinned base, all three prepared server trees matched the original local test sources after newline normalization. The roster check passed for each. With local data, 21 Antonio and 39 Osiris integration tests passed. These check the implementation, not accuracy against the former live servers. The Windows panel was compiled separately. No full game session is needed for the synthetic checks.

Contributions that isolate a reproducible behavior are welcome. Please include the profile, revision, input sequence and expected vs observed behavior. Keep client data, personal saves and raw logs out of issues and pull requests.

Unofficial community experiments. The upstream code is credited in [NOTICE.md](NOTICE.md). The profile changes, packaging and tests are distributed under [GNU AGPL v3 only](LICENSE) with the same additional permission. Game content belongs to its respective owners. No affiliation with or endorsement by NetEase or Bungie.
