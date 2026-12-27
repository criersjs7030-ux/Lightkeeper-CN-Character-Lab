# 奥西里斯 V12 国服靶场版

[English](README.md) · [实验室首页](../../../README.zh-CN.md) · [技能与按键](../../../README.zh-CN.md#奥西里斯的靶场操作)

进入 **角色 → 总览**，点击谭 2 号名字旁的星标切到奥西里斯。等他托起晶体、晶体解离，再去靶场按 **Q → Q** 释放火凤。再点一次星标就能切回谭 2 号。两人的武器、神器和遗物等级分别保存。

星标复用谭 2 号原有栏位，V12 没有新增独立的奥西里斯卡位。国服客户端能读原版开发整表，但未能加载本次测试中重新封装的角色表和遗物表。封装结构或索引是否影响加载仍待查证。仅修改服务端列表，无法让客户端识别新增条目。部分原生界面因此仍会读取谭 2 号的资料。切到奥西里斯时，PC 版会在已适配的页面用展示框覆盖头像、名字和遗物技能说明。

这是面向已有国服离线运行环境的 Windows PC 源码版，包含[靶场服务端](server)、[专属界面](ui)和[模型适配](model)。请单独新建测试目录，保留自己的主游戏和主线存档。

## 准备工作

1. 下载完整仓库。V12 会复用 [profiles/h113](../../../profiles/h113) 里的源码。跳过旧版角色栏安装器和旧版 PC 渲染组件。
2. 按[独立预览指南](../../../profiles/h113/preview)准备 Virtue3d 的原始 #2 模型包和 Quaternius / KinemIQ 动作包。指南提供了来源、大小和校验值。先生成 `../OsirisPreview`，保留其中的 `headers/` 和 `rig/`。默认骨架的关节位置可能略有差别。若要尽量贴近本机效果，可按[模型转换说明](../../../profiles/h113/model_build)使用自己的参考姿势对齐。
3. 使用 Windows x64 的 Visual Studio 开发者 PowerShell，确保可以调用 Git、Python 3.12 以上、Clang、CMake 3.25 以上、Ninja 和 Vulkan SDK 的 `glslangValidator`。下方示例关闭了可选的 FSR3，游戏需要支持 Vulkan 的显卡。
4. 准备一套能正常启动的独立国服测试环境，示例根目录为 `../lk-tests`。配套客户端需要有 h104、h113 及其遗物和技能记录。安装脚本无法补齐客户端缺失的表项。

## 编译服务端与渲染组件

在本仓库根目录执行。服务端和渲染组件使用**两个不同版本**的上游源码。脚本会检查待修改文件，在新目录里应用补丁。已有对应版本的干净源码时可从 `$v` 开始。某条命令失败时先处理报错。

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

如已在本机编译着色器，可在 `stage` 命令末尾加上 `--spirv-dir 路径`，指向含 `model.vert.spv` 和 `model.frag.spv` 的目录。最后一步会安装 `portrait12.exe` 和五份本地模型文件。预览及编译输出都留在本机。

## 放入自己的国服运行数据

| 相对于仓库根目录的位置 | 要求 |
| --- | --- |
| `../lk-tests/dump/` | 保留配套国服客户端的 `apk/` 和 `data/` 结构 |
| `../lk-tests/toolchain/` | 已能运行的国服环境里的 `py314/python.exe`、`portable/ucrt64/bin/openssl.exe` 和 `openssl.cnf` |
| `../OsirisV12/runtime/` | 一份独立的国服运行数据，含完整匹配的 `tables/` 和本地内容。如有 `rpc_names.json` 也可保留。排除已有存档、日志和私人设置 |
| `../OsirisV12/restore/probe.json` | 单独准备一个已过教学的测试档，仅含一位已命名玩家，数字键与 `roleid` 匹配。如有 `login_step`，值应为 30 |
| `../OsirisV12/fonts/` | 可选的本地字体 `w7arial.ttf` 和 `w9arial.ttf`，缺省使用微软雅黑 UI |

请使用独立副本，不要链接到其他存档。首次启动前保持 `runtime/training.json` 不存在。[seed.py](seed.py) 只初始化一次，拒绝覆盖已有档。初始战队等级为 120，谭 2 号 Q 为 1 级，奥西里斯 Q 为 3 级、V 和超能为 1 级，升华 5 级。另有 5 级好战和感应、备用斥候步枪、构件和养成材料。后续启动会沿用测试进度。

## 验证与启动

~~~powershell
python -I -B "$v/test_server.py" ../OsirisV12 ../OsirisV12/runtime/tables
python -I -B ../OsirisV12/run.py --root ../lk-tests --check
python -I -B ../OsirisV12/run.py --root ../lk-tests
~~~

第一条命令通过临时会话执行 10 项服务端测试，第二条只检查必要路径，不创建存档。第三条才会启动游戏。战斗提示默认为英文，可追加 `--tips zh` 切换中文，或用 `--tips off` 隐藏提示。国服菜单和遗物正文仍为中文。显卡负载过高时可加 `--draw 1280x720`。

| 操作 | 预期结果 |
| --- | --- |
| 点击星标，等待两秒 | 头像、名字、模型和遗物信息随角色切换。切换保护结束后再消耗材料 |
| 给奥西里斯的 Q 升一级，再切回谭 2 号重新打开遗物页 | 奥西里斯 Q 为 4 级，谭 2 号仍为 1 级。费用不符时拒绝扣料 |
| 装上闲置的适配武器或神器，来回切换，再重进游戏 | 两人各自保留装备。另一人正在使用的装备受保护 |
| 在靶场连按两次 Q | 火凤按目标分别计时，计入[召唤物神器加成](server/summons.py) |

## 限制与排查

- 两人在服务端分别记录数据，客户端仍共用一个原生 h104 栏位。PC 渲染组件在部分原生界面上绘制专属头像、名字、技能图标与说明，升级请求由原生控件发出。界面布局改变可能影响识别。部分标签、故事书和升华页仍可能显示谭 2 号的信息。奥西里斯的天赋、升华和头盔显示暂不能编辑。
- 只有技能变化时，确认运行的是这个目录里的 `run.py`，并检查 `portrait12.exe`、`osiris_avatar.png` 和 `rig/`。启动报错可在本机检查 `runtime/server.out.txt` 和 `runtime/client.out.txt`。请勿公开上传客户端、测试档、原模型、运行数据或原始日志。
- 本次发布验证了服务端测试和 PC 端编译。整套发布版尚未重新实机走完流程，部分战斗机制仍为实验性还原。
- [专属头像](osiris_avatar.png)是为实验室制作的 AI 同人图。原模型页面注明游戏资产来自 Bungie。游戏和模型权利归各自权利人。源码署名和许可见 [NOTICE](../../../NOTICE.md)。
