# V40 时间分身渲染器

[English](README.md) · [模型构建](../model/) · [战斗界面](../ui/) · [技能逻辑](../combat/)

第二次按 **F** 后，分身复现前四秒的攻击。黎明神剑的金色弯月从分身手中飞向目标，亮刃内侧带有琥珀色渐变、羽纹和碎金。荷鲁斯之眼使用金色枪线。命中闪光取决于战斗结算消息，渲染器本身不产生伤害。

本目录提供金色版原始 GLSL、动作和绘制代码，以及给 Windows Vulkan 宿主使用的 C 接口。需要开发者把接口接入已有的本地渲染程序。V12 的材质、绑定布局和角色切换方式均与本版不同，单独复制着色器不能升级 V12。仓库不提供客户端、可执行文件、私人模型或测试存档。

## 编译和检查

在本目录使用 x64 Visual Studio 开发者 PowerShell，准备 Python 3.11 或更高版本、支持 C17 的编译器和 Vulkan SDK。确保能直接执行 `glslangValidator`。

```powershell
$out = Join-Path $env:TEMP ("v40-" + [guid]::NewGuid())
python -I -B check.py --compile
python -I -B build.py $out
cl /nologo /utf-8 /std:c17 /O1 /DV40_HOST "/I$out" "/I$env:VULKAN_SDK\Include" "/Fo$out\test.obj" "/Fe$out\test.exe" test_pose.c
& "$out\test.exe"
```

任一步失败即停止。两个 Python 命令也可附加 `--node-glslang PATH`，指定本机的 `@webgpu/glslang/dist/node-devel/glslang.js`。只运行 `python -I -B check.py` 可离线核对头文件依赖、1200 帧动作数据和两份着色器。生成的 SPIR-V 和 C 数组仅存放在新输出目录。

## 接入方式

1. 用[模型构建脚本](../model/build.py)生成本机资源。测试档的工作目录应与 `model_v8/` 和 `native16/` 同级。服务端和渲染宿主使用同一个测试档的 `runtime/` 目录，并设置 `H113_TALENTS40=1`。
2. 在一个 C 编译单元内引入输出目录的 [v40.h](include/v40.h)。在单设备、串行渲染线程上初始化 `v40_device`，创建图形管线时按 `v40_shader_id` 计算的两个阶段标识缓存 `v40_pipeline` 返回值。皮肤材质需要五个颜色附件和四个存储缓冲区。宿主负责防止 128 个姿态槽循环写入仍在使用中的位置。
3. 每帧调用一次 `v40_frame`。角色快照传空指针时读取 `runtime/body16.slot`，也可显式传入出战与预览角色。战斗模式为 90，总览为 13。宿主提供当前标签页、旋转角度和展示场景编号。
4. 渲染通道起止处调用 `c16begin` 和 `c16finish`。在本地角色批次绘制前，用宿主当前绑定的管线和缓冲区构造 `mrec`，传给 `v40_draw`。现场和手臂骨骼数据为 6340 字节，阴影为 6256 字节，缺失时传空指针和零长度。返回 false 时继续原有绘制。具体参数见[英文接口说明](README.md#connect-a-local-vulkan-host)。
5. 退出时等待 GPU 空闲，依次释放缓存的非空替代管线并调用 `v40_shutdown()`，最后销毁设备。

## 已知边界

- 分身使用当前镜头和四秒前的骨骼姿态。第一人称优先使用阴影骨架，缺失时使用单独求解的持枪姿势。
- [战斗模块](../combat/server/motion40.py)发布 `pose40.bin`。四秒结束时最后一击可能来不及显示金色碎光。渲染停顿时连续枪击也可能共用一次可见闪光，伤害由服务端独立结算。
- 本机完整测试版已在独立靶场实测。这里导出的接口另行通过了编译和 CPU 侧检查，尚未用新的第三方宿主完成整套实机验证。

抱臂待机取自 Quaternius 的 Universal Animation Library，由 KinemIQ 导出，采用 CC0。实验室进行了动作重定向与混合，并自行制作出场、晶体和翻书动作。六个 `.inc` 文件是姿态关键帧的 C 初始化表。
