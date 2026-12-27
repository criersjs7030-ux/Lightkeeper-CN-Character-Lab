# Optional Osiris practice roster

> [Osiris V12](../../../integrations/osiris/v12) · [中文版](../../../integrations/osiris/v12/README.zh-CN.md) — For the portrait, switching and progression, follow the V12 guide. This page covers the earlier standalone experiment.

This variant uses the star beside Tan-2's name in **Characters → Overview** to switch between two server loadouts. The client still has one card, keyed by `h104`. Its portrait and title can still show Tan-2. The server changes the active abilities, relic and equipment without restarting the session. A separate renderer is required for the Osiris model.

## Prepare a new profile

Use the same [pinned server and private CN test environment](../../../README.md#whats-needed-for-integration) as the normal h113 profile. From the repository root, run the following command with Python 3.14 and Git available.

```powershell
python -I -B profiles/h113/roster/prepare_roster.py ../lk-base/server ../lk-tests/local/h113/roster
```

The builder applies the regular h113 changes first, then adds shared-card handling to that copy only. It refuses an existing output directory. Leave the standard profile, client files and story save in place.

Supply matching `runtime/tables/` and `runtime/rpc_names.json` in the new directory. The role table needs both `h104` and `h113`. From that directory, run both checks before launching.

```powershell
python -I -B test_roster.py
python -I -B test_skill_loop.py
```

The roster suite uses the prepared server's login and role handlers with synthetic inputs, a temporary database and captured outgoing calls. It checks both directions, third-character selection, favorites, stale input and blocked purchases. These tests do not open a game window or validate client visuals.

## Try it in the range

Use your own disposable, post-tutorial `restore/probe.json` and the test environment described in the root guide. Keep this folder three levels below its test root as in the example. On Windows, run the following from the new directory.

```powershell
python -I -B run.py
```

The launcher starts as Osiris in the practice range. It initializes `runtime/roster.json` from the disposable seed once. The optional `--verify113` flag resets only its separate `runtime/roster_verify.json`. English prompts are the default. Add `--tips zh` for Chinese or `--tips off` for silent prompts.

1. After loading, try **Q → Q** to check the homing phoenix.
2. Open Tan-2's overview. Click the star beside the name once. Close the roster and check Tan-2's skills. Repeated star clicks within 0.65 seconds of a switch are ignored.
3. Click that star again for Osiris. In `runtime/server.out.txt`, look for `Shared card h104 -> h113`.
4. Select a third character normally. Selecting Tan-2's card deploys Tan-2. Pressing the star on that card deploys Osiris. Other characters keep their normal favorite buttons.

## Scope

- The practice server keeps each owner's weapons, artifact slots, relic levels and ascension data separate. Gear changes are disabled in this variant, including swaps initiated by another character. Relic upgrades, resets, ascension and helmet changes on the shared card are disabled to prevent spending against the wrong owner.
- The one-way `runtime/portrait.owner` marker holds the deployed role ID as ASCII without a newline. Only `h113` requests Osiris. A local renderer should read this marker during the running session and revert on other IDs or on exit. Changing the file cannot switch characters. The marker does not track an undeployed portrait selected for inspection.
- There is one shared card. The default build uses your client's own graphics. To try the [optional PC renderer](../lightkeeper), follow its build guide and pass `--graphics113`. The private name and portrait overlays are separate. The optional relic panel from the standard profile provides its own text only when configured.
