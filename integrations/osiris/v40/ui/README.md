# V40 Osiris HUD and native skill cards

[中文说明](#中文说明) · [Combat modules](../combat) · [Renderer](../render)

The V40 server supplies the h113 role, relic, upgrade values and glossary to the CN practice client. Slot 171 owns both Supers. The weapon and sword paths share its upgrade costs. The earlier split card 812 is unused. The project uses an existing portrait reference until the host provides a compatible replacement. The CN profile has no registered animated atlas for this role.

## Check the captions

From this directory, use Python 3.11 or later. The following commands run entirely in memory with a synthetic h113 roster. They require the sibling `combat/server` and `locale` source folders. No game, unpacked tables, network access or practice save is needed.

```sh
python -I -B -X utf8 check.py --lang cn
python -I -B -X utf8 check.py --lang en --show --level 18 --prime 5
```

The checker verifies 27 cards, 23 custom glossary entries, nine eligible buff rows and every skill level from 1 through 18. It compares native parameter references with the independent values for all five weapon mastery ranks. `--level` selects the preview level for Q, V and the shared Super. `--prime` selects a separate ascension rank from 1 through 5. To test a prepared server, add `--server PATH_TO_SERVER_HAND23`.

The [practice launcher](../practice/run.py) defaults to English. Use `--lang cn` for Chinese. A custom host selects English at startup with `H113_TALENTS40=1` and `H113_LANG=en`. The server setup copies `hud_en40.py` alongside the combat modules and loads the [English cards](../locale/relic_en40.py). English covers the Osiris profile. The CN client menus, other characters, common system prompts and unmodified asset names remain in their original language. Search aliases and data keys stay intact. The test checks the data sent to native widgets. Check line breaks and layout in your own matching client.

## PC controls and HUD

The C17 headers target a Windows x64 host. From a Visual Studio x64 Native Tools prompt, run this offline check.

```sh
python -I -B -X utf8 check.py --lang en --msvc
```

The check compiles in a fresh temporary directory and uses synthetic clocks and memory buffers. It tests the gold ready border on Q, the distinct F emblems, countdown, Eye takeoff, active form and second-F packets. The test does not start the game or send any desktop input.

For an existing compatible practice host, include `headers/hud40.h` and `headers/eye_input29.h` in one translation unit. Link Gdi32 and User32. Preserve the host's own UI and presentation lifecycle.

1. Start the PC host in its isolated practice directory with the same talent preset as the server. Both components use the same machine's monotonic clock and the practice profile's `runtime` folder.
2. Supply `volatile LONG model_target` from the host. The value `(113 << 8) | 90` denotes a deployed h113 in battle. Clear the battle flag before opening a menu or changing roles. Keep the original key event when `h113_eye_input29(code, down, repeat)` returns false. Forward both down and up events. The host maps F to 34 and Q to 45. Call `eye30_tick(action)` on the practice input thread for the acknowledged Eye lift. The callback accepts the same local key arguments.
3. For a top-down, 16:9 PC viewport at the standard HUD scale, call `paint_hud40(dst, pitch, width, height, rgba, battle113)` on a fresh owned pixel buffer. Use a byte pitch and supply at least `pitch * height` bytes. Set `rgba` to false for BGRA. The helper returns true if it painted. For a custom layout, pass your measured icon rectangles to `route_paint28` or `q_rim35` after reading `current_hud35`.
4. Keep the local route clock and input files private to the disposable profile. The server owns their creation and validates all requests. A missing clock leaves the HUD unchanged. The first F activates Daybreak after empowered QQ or Eye of Horus after empowered QV. With talent six unlocked, press F again during either Super to replay the last four seconds of eligible attacks.

## 中文说明

V40 的黎明神剑和荷鲁斯之眼共用遗物技能 171，升级材料只扣一次。两个超能显示在同一张原生技能页。测试启动器默认英文，加 `--lang cn` 可切到中文。英文模式翻译奥西里斯专属的说明、天赋、词条、物品和增益，通用菜单及其他角色仍沿用国服原文。角色名搜索别名和逻辑字段保持原值。动态头像仍需要已注册的图集。

在当前目录运行上面的检查命令，可用 `--lang cn` 或 `--lang en` 切换。加上 `--show` 可读到填入等级数值后的技能说明。检查使用内存中的模拟角色记录，无需游戏资源或主线存档。英文换行效果需要在实际国服客户端确认。

PC 端的 Q 金边表示可以强化。强化 QQ 或 QV 后，F 图标显示对应的超能及 8 秒倒计时。解锁六天赋后，在超能期间再次按 F 召唤时间分身。使用 Visual Studio 的 x64 开发者命令行加 `--msvc` 可测试绘制、倒计时和按键消息。该测试只用临时目录和内存缓冲区，不会启动客户端。
