# V40 practice launcher

[Overview](../) · [中文指南](../README.zh-CN.md) · [Full skill guide](../locale/Skills.md)

Use an **independent Windows practice root**. The launcher validates paths, chooses a local port and starts your existing CN practice host and the prepared server. It never downloads client data. The profile path is `FreshRoot/local/roster113/play_avatar16`. The source checkout can live outside it.

| Under FreshRoot | Local input |
| --- | --- |
| `toolchain/py314/python.exe`, `toolchain/portable/ucrt64/bin/openssl.exe`, `toolchain/openssl.cnf` | Working Lightkeeper Windows toolchain with dependencies for the server |
| `dump/` | Your own supported CN client installation as used by your offline host |
| `local/roster113/model_v8/rig/` and `local/roster113/native16/` | Output of [the model builder](../model/) |
| `local/roster113/play_avatar16/` | The new profile prepared by [combat/prepare.py](../combat/prepare.py) |

Inside **play_avatar16** provide these local inputs separately.

* `hand31.exe` is the filename expected for your manual PC host with [V40 renderer](../render/) and [HUD](../ui/) integrated. Host interfaces must support portrait resources and the local V40 pose clock. The executable is external.
* `server_hand23/` contains the prepared Python server. Your compatible host supplies the native row adapter and the CN range file described under [combat](../combat/).
* `runtime/` needs the host's clean local practice runtime including CN tables, levels and client configuration. Keep other profiles, account files, saves and logs out. The [benchmark](../bench/) needs tables only.
* `restore/probe.json` is a private copy of a disposable, single-character Lightkeeper profile after the tutorial. Start from a clean profile to avoid gear collisions. Never commit this file.
* `avatar148.bc7` and `avatar60.bc7` are built locally from the lab's existing portrait by `portrait.py`. It needs MSVC, the Windows SDK and D3D11 WARP.

Use the [commands in the main guide](../README.md#build-a-separate-practice-profile) in order. The full profile starts with level 18 skills, all six talents, the Solar scout and linear fusion rifle, and the configured pair of artifacts. The separate progression preset starts with Q at 3, V and the Super at 1 and no talents. The rest of the roster depends on your own tutorial fixture. The full and progression files use different names. The launcher never resets them on a language change.

~~~powershell
$v = "integrations/osiris/v40"
$p = "../FreshRoot/local/roster113/play_avatar16"
python -I -B -X utf8 "$v/practice/seed.py" $p --growth
python -I -B -X utf8 "$v/practice/run.py" $p --growth --lang cn --check
python -I -B -X utf8 "$v/practice/run.py" $p --growth --lang cn
~~~

The check validates expected paths and basic sizes only. It cannot prove host compatibility. The PC host owns installation-specific device setup and runtime resources. Do not put these files into a story profile or the V12 directory.
