# Osiris V12 for the CN practice range

[中文说明](README.zh-CN.md) · [Lab home](../../../README.md) · [Combat controls](../../../README.md#osiris-on-the-practice-range)

Open **Characters → Overview** and click the star next to Tan-2's name. Watch Osiris raise the crystal, try **Q → Q** on a target, then use the same star to switch back. Both characters keep their own relic levels, weapons and artifacts within one session.

The star reuses Tan-2’s native slot. V12 adds no separate Osiris card. The CN client read the original development tables but failed to load our repacked character and relic tables in testing. We have yet to isolate the cause or confirm whether the package layout or index contributed. Changing the server roster alone cannot make the client recognize a new entry. Some menus therefore still look up Tan-2’s data. When Osiris is selected, the PC overlay replaces the visible portrait, name and relic skill descriptions in the supported views.

V12 is a Windows PC source release for people with a working local CN environment. It combines the lab's [practice server](server), [PC interface](ui) and [model integration](model). Use a new folder for each build. Keep your main save and installation separate.

## Before building

1. Clone the **whole lab**. V12 reuses files under [profiles/h113](../../../profiles/h113). Skip the old roster installer and the old PC renderer.
2. Build the [standalone preview](../../../profiles/h113/preview) as `../OsirisPreview`. Its guide links to the exact Virtue3d #2 package and Quaternius / KinemIQ motions and lists their checksums. Keep both `headers/` and `rig/`. The default skeleton can differ slightly at the joints. For the closest match, use your own reference pose as described in [model conversion](../../../profiles/h113/model_build).
3. Use a Windows x64 Visual Studio developer PowerShell with Git, Python 3.12+, Clang, CMake 3.25+, Ninja and Vulkan SDK's `glslangValidator` on PATH. The example builds without optional FSR3. Use a Vulkan-capable GPU for play.
4. Have a separate, working CN test environment ready. The example calls its root `../lk-tests`. The matching client must contain h104, h113, their relics and skills. The scripts cannot supply missing client records.

## Build both halves

Run these commands from the lab root. Stop on the first failure. The server and loader use **different commits**. The scripts check the upstream files they change and apply patches in fresh directories. If you already have the clean worktrees, start at `$v`.

~~~powershell
git clone https://github.com/KIexster/Project-Lightkeeper.git ../lk-src
git -C ../lk-src worktree add --detach ../lk-server 89713ed4c9ac79c00bde8b266a0b4f3935de156f
git -C ../lk-src worktree add --detach ../lk-pc 7c5bd1898d095dcb9ac17c75a05afdc2039a0f81
$v = "integrations/osiris/v12"
python -I -B "$v/prepare.py" ../lk-server/server ../OsirisV12
python -I -B "$v/renderer.py" stage ../lk-pc/loader ../OsirisPreview ../osiris-v12-loader
cmake -S ../osiris-v12-loader -B ../osiris-v12-build -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_ASM_COMPILER=clang -DCMAKE_CXX_COMPILER=NOTFOUND -DCMAKE_BUILD_TYPE=Release
cmake --build ../osiris-v12-build --target drloader
python -I -B "$v/renderer.py" install ../osiris-v12-build/drloader.exe ../OsirisPreview ../OsirisV12
~~~

Stage accepts `--spirv-dir PATH` for your own previously compiled `model.vert.spv` and `model.frag.spv`. Installation places `portrait12.exe` and five local rig files in the practice directory. Keep the preview and build outputs private.

## Supply your local inputs

| Path relative to the lab root | Contents |
| --- | --- |
| `../lk-tests/dump/` | Your matching CN client dump, with its original `apk/` and `data/` layout |
| `../lk-tests/toolchain/` | The working CN environment's `py314/python.exe`, `portable/ucrt64/bin/openssl.exe` and `openssl.cnf` |
| `../OsirisV12/runtime/` | An independent working copy of the CN runtime data, including the full matching `tables/` and local content. Keep `rpc_names.json` if available. Exclude saves, logs and personal settings. |
| `../OsirisV12/restore/probe.json` | A disposable, post-tutorial test save with one named avatar, numeric key and matching `roleid`. Use `login_step` 30 if present. |
| `../OsirisV12/fonts/` | Optional local `w7arial.ttf` and `w9arial.ttf`. The fallback is Microsoft YaHei UI. |

Use independent copies. Avoid links to other profiles. Leave `runtime/training.json` absent for the first launch. [seed.py](seed.py) makes that file once and refuses to overwrite it. The new practice save starts with team level 120, Tan-2 Q1, Osiris Q3, V1, Super 1, ascension 5, two rank-5 summon artifacts, a spare scout rifle, modules and materials. Later launches reuse this save.

## Verify and play

~~~powershell
python -I -B "$v/test_server.py" ../OsirisV12 ../OsirisV12/runtime/tables
python -I -B ../OsirisV12/run.py --root ../lk-tests --check
python -I -B ../OsirisV12/run.py --root ../lk-tests
~~~

The first command runs ten tests on temporary server sessions. The second checks required paths without creating a save. Only the last command starts the game. English combat tips are the default. Add `--tips zh` or `--tips off` for Chinese or no prompts. To reduce GPU load try `--draw 1280x720`. The CN menus and relic descriptions stay in Chinese.

| Check | Expected result |
| --- | --- |
| Click the star, then wait two seconds | The portrait, name, model and relic details change together. Wait for the switch guard before spending materials. |
| Upgrade Q once on Osiris, switch back and reopen the page | Osiris has Q4, Tan-2 has Q1. The server rejects mismatched costs and equipment still worn by the hidden character. |
| Equip a spare compatible weapon or artifact, switch twice and relaunch | Each character keeps their own loadout. |
| Cast Q twice on the range | The phoenix uses separate hit timers per target and [summon bonuses](server/summons.py). |

## Limits and troubleshooting

- One native h104 slot hosts two server profiles. The PC renderer draws the custom portrait, name, icons and descriptions over parts of the native interface. The native upgrade controls send the request. Layout changes can affect recognition. Some labels, story and ascension pages can still refer to Tan-2. Osiris talent, ascension and helmet edits are unavailable.
- If the skills change alone, verify that you started this directory's `run.py` with its own `portrait12.exe`, `osiris_avatar.png` and `rig/`. For launch failures, check `runtime/server.out.txt` and `runtime/client.out.txt` locally. Never post a dump, save, private model, runtime or raw log.
- The server checks and PC build were exercised locally. A complete playthrough of this packaged build has yet to be verified. Combat behavior is experimental.
- [osiris_avatar.png](osiris_avatar.png) is AI-generated fan art for this lab. The model source credits Bungie. Game and model rights remain with their respective holders. See [NOTICE](../../../NOTICE.md) for code credits and licensing.
