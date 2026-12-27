# Lightkeeper CN Character Lab

[中文说明](README.zh-CN.md) · [Project Lightkeeper](https://github.com/KIexster/Project-Lightkeeper) · [Server revision for the seven profiles](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f)

This lab documents character experiments for the Chinese client of *Destiny: Rising*. Thanks to the Project Lightkeeper contributors for making these experiments possible.

| Project | Where to start |
| --- | --- |
| **[Osiris model and roster](integrations/osiris)** | [Overview](#osiris-model-and-roster) · [Preview the idle](profiles/h113/preview) · [Switch characters](profiles/h113/roster) · [PC renderer](profiles/h113/lightkeeper) |
| **[Released character mechanics](#released-character-mechanics)** | [Tariq · h311](mechanics/tarik/README.md) covers passive energy gain and weapon mastery. |
| **[Unreleased character kits](#unreleased-character-kits)** | Explore six experimental kits and one native roster test. [Check and prepare the seven profiles](#check-the-code). |

## Osiris model and roster

[Integration guide and version checklist](integrations/osiris) · [Skill kit and controls](#osiris-on-the-practice-range)

In **Characters → Overview**, click the star beside Tan-2's name to switch to Osiris. Click it again to switch back without restarting. The [shared-card variant](profiles/h113/roster) keeps separate weapons, artifact slots, relic levels and ascension data for the two characters. To test the switch, try [Osiris's Q → Q combo](#osiris-on-the-practice-range) on the range.

The public build uses **one native card** with Tan-2's name and portrait. Equipment changes and shared-card upgrades are disabled to prevent spending materials on the wrong character. The private V12 interface and progression features are outside this release.

The [idle and shader source](profiles/h113/presentation) covers the palm crystal dissolving into 144 fragments, the collar correction and feather motion. The [render adapter](profiles/h113/render) supports a standalone preview and Vulkan. The server profile alone displays the existing client model.

### Reproduce the Osiris model

**[Start with the standalone viewer](profiles/h113/preview)** to check the 12-second idle, palm crystal, feather motion and Solar material. Download [Virtue3d's original #2 package on VRCMods](https://vrcmods.com/item?id=8464) and the [KinemIQ GLB motion pack](https://github.com/Kinemiq/free-game-animations/releases/tag/v1.0). The builder checks both files and generates the meshes, textures and motion locally. The avatar page credits Bungie. The two CC0 animation tracks are from Quaternius and KinemIQ.

To use the model in the CN practice range, follow these steps in order.

1. Finish the viewer build and keep the output folder. [Model conversion details](profiles/h113/model_build) explain the optional reference pose.
2. Use the [shared-card installer](profiles/h113/roster) in a **fresh test profile**. For Osiris alone, the [standard h113 setup](#check-the-code) also works. Both require [your own CN runtime and matching tables](#whats-needed-for-integration).
3. Build the [experimental PC renderer](profiles/h113/lightkeeper) and install it in that profile. The graphics and server checkouts use **different pinned revisions**. Run `python -I -B run.py --range113 --graphics113` in the prepared directory. Omit `--graphics113` to keep the original renderer.

## Released character mechanics

[**Tariq · h311**](mechanics/tarik/README.md) restores passive energy gain and weapon mastery using measurements from the live CN practice range. The guide covers how hits on multiple targets and additional mastery hits contribute to the meter. This work has its own checks and sits outside the seven test profiles.

## Unreleased character kits

Six profiles explore ability kits. The seventh, TDB114, tests an existing roster entry. Each uses its own session. The server rules are local interpretations, and roster switching, progression and some skill interactions remain incomplete.

| Profile | Where to start | What still needs work |
| --- | --- | --- |
| [H315 · Wolf variant](profiles/h315) | [Empowered skills, sword field and Super](profiles/h315/server/wolf315.py), [combat tests](profiles/h315/test_skill_loop.py) | Separate from awakened Wolf (H308). V uses a fallback when the client omits hits. Traits, mastery and talents are incomplete. |
| [H110 · Crystal](profiles/h110) | [Decoys, marks and charged beam](profiles/h110/server/crystal.py), [combat tests](profiles/h110/test_skill_loop.py) | Placeholder name and borrowed model. Aggro, team effects and talents remain incomplete. |
| [Sima Mir · h209](profiles/h209) | [Infestation, ambush, shards and Super](profiles/h209/server/sima.py), [regression tests](profiles/h209/test_skill_loop.py) | Solo test. Shard pickups are simulated. Damage, timing and some triggers are estimates. Mastery upgrades and several traits remain unverified. |
| [Sjur Eido · h314](profiles/h314) | [Bow marks, armor, mastery and Super](profiles/h314/server/sjur.py), [hit and cooldown tests](profiles/h314/test_skill_loop.py) | Separate session. Damage, energy gains and the mark-to-armor link are estimates. Only the first mastery level has local behavior. |
| [Osiris · h113](profiles/h113) | [Q/V branches and Super](profiles/h113/server/osiris.py), [effects and precision hits](profiles/h113/server/osiris_effects.py), [client feedback](profiles/h113/server/osiris_native.py) | Separate session. Some targeting, damage, healing, timing and effect choices are estimates. The optional relic panel is a Windows overlay. |
| [Antonio · h111](profiles/h111) | [Energy, construct, recall, invasion and detonation](profiles/h111/server/antonio.py) | Separate session. Energy changes, stack behavior and damage are experimental. A proxy represents the construct. |
| [TDB114 · h114](profiles/tdb114) | [Roster filter](profiles/tdb114/integration.patch) and [test entry point](profiles/tdb114/run.py) | The existing client entry can appear. Switching away can leave it unselectable. This profile adds no replacement ability logic. |

### Osiris on the practice range

The h113 profile now shows **English combat prompts by default**. In a prepared h113 directory run `python -I -B run.py --range113`. Add `--tips zh` for Chinese or `--tips off` to hide skill prompts while keeping damage numbers. `--quiet-tips` also turns them off. The setting covers this profile's messages. The CN client's menus, quest tracker, voice subtitles and optional relic panel keep their own language.

Press the second key within ten seconds. Each completed branch costs 40 Solar energy. These are descriptive English labels for the local implementation.

| Input | What to look for |
| --- | --- |
| Q → Q | A homing phoenix that can hit multiple targets on a pass. |
| Q → V | A weak point that moves after a hit. |
| V → Q | Seven seconds of healing. Precision hits extend the effect. |
| V → V | A field that locks onto nearby targets within five metres. |
| F | Daybreak. Hold the left mouse button for sword attacks, press Q to dash or V to dive. |

[Phoenix damage](profiles/h113/server/phoenix_radius.py) now follows projectile contacts. Each target has a separate 0.2 s hit interval. The first damaging hit starts a five-second window. Kills extend it by one second each, up to ten seconds. Base damage per hit ranges from 65 at Q rank 1 to 260 at rank 18. Profiles without rank data use rank 1. A confirmed inward pass can add one projected hit between two and three metres on stationary practice captains. Moving enemies use reported contacts only.

The phoenix carries a summon source. Hosts can implement `session.osiris_summon_bonus(source, target)` to return a fractional bonus such as `0.25` for 25%. The default bonus is zero. The private build's artifact system is separate.

### H315 on the practice range

The CN client labels this Wolf variant `[315]TBD315`. It has its own relic (315) and Super transformation (21). On the PC layout, try **three sidearm hits → Q → three more hits → aim and release V → F → hold fire**.

- Three weapon hits fill the passive. The next Q or V consumes the stacks and grants a temporary shield for four seconds. Q and V have separate 13-second cooldowns.
- **Q** leaves a field for four seconds. In a two-target CN test, each target took 235 damage followed by four ticks of 42. Empowered Q dealt 352.5 followed by four ticks of 63.
- **V** splits three slashes, or six when empowered, across nearby targets. The original Z binding did not respond in the CN test, so this profile uses V. The code retains the names `Z` and `EZ`. If a confirmed cast produces no hit report within about 0.32 seconds, the server uses the center reported by the client to select targets.
- **F** starts a 15-second Super. Hold fire to swing the sword. Both the main and split projectiles dealt damage in the CN test. The crossbow worked again after the Super ended.
- Weapon hits also build a separate six-stack bonus. At six stacks, the next weapon hit dealt an extra 188 damage in the test.

Stack triggers, targeting, timing and damage are local estimates. This profile leaves H308's awakening and cooldowns unchanged.

### H110 on the practice range

The CN client lists the character as `[110]TBD`. **Crystal** is the relic name. This test uses Estela's model. Try **Q → F → hold and release fire**, then test **V → repeated bow hits** separately. The English skill descriptions below are working translations.

- **Q** places three decoys. Nearby enemies take damage and freeze for three seconds. Untriggered decoys disappear after ten seconds. In the CN tests the client reported three identical placeholder coordinates. In that case the profile spreads the decoys in front of the player.
- **F** activates the Super. Hold fire for up to two seconds and release to shoot a beam. The beam deals more damage against marked or frozen targets. The two bonuses do not stack. Q and V still work during the Super.
- **V** has three charges. A hit marks the target for ten seconds. Bow or sniper hits on a marked target restore 25 energy to V and build a stack. At four stacks, the next bow or sniper hit consumes them for bonus damage.

In a CN field test, one Q froze four enemies and the next beam took down five minor enemies. The range test confirmed the four stacks and the extra damage on the fifth bow hit. The sniper path has only had synthetic tests. Damage, energy gains, freeze duration and bonus conditions are estimates. The native reticle can report errors during V and the Super, so the charge indicator can be inaccurate.

The showcase uses a separate range with three lower-health targets and the quest tracker hidden. The public practice profile keeps two high-health targets for repeated tests.

### Sima Mir on the practice range

Try **V → Q → fire → Q**, then **F**. Press **T** to switch camera views on the PC layout.

- Hit a target with V. It takes a bite every three seconds for 12 seconds. Multiple projectiles from the same cast apply the effect once per target.
- Aim Q at the ground by that target. Once the blue field appears, shoot the infested target. The field absorbs nearby shards, increasing its radius and burst damage. Press Q again to detonate, or wait eight seconds. The 12-second cooldown starts when the field bursts.
- Shards restore shields. The field releases the shards it collected on detonation. Outside the field, walk close to collect them or wait ten seconds. Excess shield points absorb incoming damage for a limited time.
- Press F, then hold fire for about half a second and release. Repeat for a total of three shots. The Super ends after three shots or 15 seconds. Fragments already in flight can still hit after it ends.

In one CN range test, a three-shard detonation dealt 413 damage. In the field, six shards produced 476 damage and restored 192 shield points. The rocket launcher also triggered a 90-damage mastery hit. These numbers describe this build. The original server rules are unverified. Sima shares Rossi-11's character model.

The Sima showcase uses a separate three-target range with the quest tracker hidden. The public profile keeps two targets.

### Sjur Eido on the practice range

Try **Q → normal bow shot → V → V → F → fire**. Keep the same target for Q and the normal shot.

- Q marks targets for 10 seconds. In this build a normal bow hit on a marked target adds a separate 75 damage at mastery level one and grants an armor charge if the extra skill is off cooldown. The character's passive meter holds 400 energy. At full energy, the next normal bow hit spends it for bonus damage and healing.
- When charged, the first V uses the extra armor skill (1243). A second V can use the regular skill (1222) if ready. Each has a 12-second cooldown. The CN client selected the extra skill first even when both were ready.
- F activates the Super for 10 seconds. Hold the fire button and release it to shoot. Each arrow can hit both targets. A second report for the same target and shot adds no damage.

In a two-target CN test, four Super shots each hit both targets once. The ordinary bow returned after the Super ended. Damage values, charge thresholds and bonus triggers still need independent confirmation. Higher mastery levels and the full trait set remain unfinished.

Use **T** to switch to third person on the PC layout. The showcase was recorded in a separate session with three practice targets and the temporary skill tips hidden. The public profile keeps the two-target range and the tips for testing.

## Check the code

For the experimental kits, you can run fifteen synthetic checks with Python alone. I used Python 3.14. No client or account is needed.

```sh
python -I -B check.py
```

For the patch and roster checks across all seven profiles, use Git and a clean upstream checkout. Run these commands from this repository. The checkout and output in this example are separate sibling directories.

```sh
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-base
git -C ../lk-base switch --detach 89713ed4c9ac79c00bde8b266a0b4f3935de156f
python -I -B check.py --server ../lk-base/server
python -I -B prepare.py h315 ../lk-base/server ../lk-tests/local/h315/skill_loop
python -I -B prepare.py h110 ../lk-base/server ../lk-tests/local/h110/skill_loop
python -I -B prepare.py h209 ../lk-base/server ../lk-tests/local/h209/skill_loop
python -I -B prepare.py h314 ../lk-base/server ../lk-tests/local/h314/skill_loop
python -I -B prepare.py h113 ../lk-base/server ../lk-tests/local/h113/skill_loop
python -I -B prepare.py h111 ../lk-base/server ../lk-tests/local/h111/skill_loop
python -I -B prepare.py tdb114 ../lk-base/server ../lk-tests/local/tdb114/native
```

`prepare.py` checks the six affected upstream files, copies Python sources, applies **one** profile's patch, and refuses to overwrite an existing output. The h111 and h113 profiles each retain h114 in their test roster. The h110, h209, h314 and h315 profiles each add only their own character to the normal roster filter. All seven profiles change that filter. Do not stack the patches or apply them to your normal save installation.

## What's needed for integration

This repository ships source only. **No APK, client libraries, assets, game tables, saves, logs or compiled binaries are included.** The preparation step does not fetch them.

- The six `test_skill_loop.py` suites use synthetic events and temporary databases. Supply your own matching server tables under the prepared profile's `runtime/tables/`. I tested with a local `runtime/rpc_names.json` as well. Run `python -I -B test_skill_loop.py` **from that prepared directory**. A private trace replay was excluded.
- The CN experiments require corresponding records in `RoleData`, `ReliquaryData` and `SkillLite/SkillInfo`, with matching weapons and transformation data. For h110, h111, h113, h209, h314 and h315 the test client also needed matching versions of all three client tables. A stock installation may lack them. Server patches cannot supply missing client data.
- The included Windows `run.py` files document the original test setup. They expect a separate working CN environment at the example `lk-tests/` root, with `build/loader/drloader.exe`, `toolchain/`, `dump/` and a disposable profile runtime. Use a test character past the tutorial. The original sessions used a private `runtime/probe.json` and a separate `restore/probe.json` for training or verification. Verification options can replace their own test files.
- For H315, H110, Sima and Sjur, run `python -I -B run.py` from the prepared profile to enter the field. For two stationary targets, add `--range315` for H315, `--range110` for H110, `--range209` for Sima or `--range314` for Sjur. Each range has its own `runtime/training.json`. The launchers initialize missing test saves from the corresponding `restore/probe.json` and keep existing saves.
- Osiris uses `--range113` for the range. Antonio needs `--active111` (add `--range111` for the range). Without the role flag its launcher defaults to Wolf. TDB114 selects 114 at startup.
- The optional [WPF panel](profiles/h113/Relic113.cs) builds with [build-panel.ps1](profiles/h113/build-panel.ps1) on Windows with .NET Framework 4.x. The launcher skips it without a local `relic113.json`. For the input format see the `Entry` fields and `sections` in the C# source.

## Verification and credits

All seven patch and roster checks passed against the pinned base. The revised h113 profile passed 50 integration tests with local data, including English, Chinese and hidden prompts. Previous runs passed 70 H315, 39 H110, 34 Sima Mir, 24 Sjur Eido and 21 Antonio integration tests. These checks exercise the local implementation. The former live server behavior remains unverified. The Windows panel was compiled separately.

Contributions that isolate a reproducible behavior are welcome. Please include the profile, revision, input sequence and expected vs observed behavior. Keep client data, personal saves and raw logs out of issues and pull requests.

Unofficial community experiments. The upstream code is credited in [NOTICE.md](NOTICE.md). The profile changes, packaging and tests are distributed under [GNU AGPL v3 only](LICENSE) with the same additional permission. Game content belongs to its respective owners. No affiliation with or endorsement by NetEase or Bungie.
