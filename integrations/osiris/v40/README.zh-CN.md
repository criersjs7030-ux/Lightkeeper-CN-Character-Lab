# 奥西里斯 V40 · 时间分身

[English](README.md) · [英文遗物技能手册](locale/Skills.md) · [六项天赋](locale/Skills.md#talents) · [单靶对照](bench/) · [保留的 V12](../v12/README.zh-CN.md)

在已适配的国服独立靶场中，奥西里斯和谭 2 号各有自己的角色栏位。两个超能共用一套遗物等级。解锁六命「律法」后，在超能期间再次按 **F**，时间分身会重现本次超能过去 4 秒内符合条件的攻击，以原实际伤害的 50% 结算，可以转火。

本次发布的是**开发用源码**。可以直接在仓库阅读技能介绍、检查中英文文案、验证分身逻辑。进入游戏还需要自行准备国服客户端、表格和适配 V40 原生数据、渲染与 HUD 的 Windows 靶场宿主。V12 的程序无法直接承载 V40。仓库不分发客户端、游戏资源、第三方模型包、可执行文件、个人存档或原始日志。

## 两条路线

| 操作 | 靶场中可以看什么 |
| --- | --- |
| 强化 **QQ** 后 8 秒内按 **F** | 黎明神剑。火凤暂停计时，三段剑光联动烈日共鸣。Q 突进，V 俯冲。 |
| 强化 **QV** 后 8 秒内按 **F** | 荷鲁斯之眼。先用日珥球命中。超能期间锁定显著弱点时间，枪击标记目标任意部位都可以击破。Q 突进，V 释放火圈。 |
| **VQ** 或 **VV** | 前者治疗，溢出转成光盾。后者击退、减伤并提供控制免疫。两种防御特技都不会选定超能。 |
| 六命，超能期间再次按 **F** | 先打出几次攻击再召唤时间分身。剑波带金色刃口、琥珀内层和细羽纹，枪击带金色弹道。本体超能结束后，已召唤的分身仍能完成剩余攻击。 |

公开版启动器默认使用英文。指定 `--lang cn` 使用中文，切换语言无需重建存档。英文适配涵盖 27 张原生技能卡、5 阶武器精通、三项特性、六项天赋、23 个自定义索引词条、角色说明和相关战斗提示。国服通用菜单和内置词条仍跟随客户端。英文为社区译文。

## 不启动游戏也能验证

完整检出仓库，在仓库根目录使用 Python 3.12 或更新版本。以下检查无需账号、客户端或游戏表格。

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

## 准备独立靶场

1. 按[服务端说明](combat/)取得 [Project Lightkeeper 89713ed](https://github.com/KIexster/Project-Lightkeeper/commit/89713ed4c9ac79c00bde8b266a0b4f3935de156f) 的原始服务端。使用新目录，保留下列路径结构。
2. 生成服务端后，按[启动器说明](practice/)准备本机国服数据、靶场文件、原生数据适配器和一份已完成教学的独立测试档。请勿使用主线存档。
3. 用自己的输入文件按[模型构建指南](model/)生成网格和贴图。将 [Vulkan 渲染组件](render/README.zh-CN.md)与 [HUD 接口](ui/)接入兼容的 PC 宿主。在 x64 Visual Studio 开发者终端构建头像。
4. 生成满配档并检查路径。若要用养成档，给生成、检查、启动三条命令均加上 `--growth`。已有存档不会被覆盖。

~~~powershell
$v = "integrations/osiris/v40"
$p = "../FreshRoot/local/roster113/play_avatar16"
python -I -B -X utf8 "$v/combat/prepare.py" ../lk-server/server $p
# 在这里补齐本机运行环境、宿主、模型和独立档。
python -I -B -X utf8 "$v/practice/portrait.py" $p
python -I -B -X utf8 "$v/practice/seed.py" $p
python -I -B -X utf8 "$v/practice/run.py" $p --lang cn --check
python -I -B -X utf8 "$v/practice/run.py" $p --lang cn
~~~

[单靶模拟](bench/)使用合成角色、固定命中序列和本机国服表，比较 32 组连招与 96 个伤害窗口。实际表现受操作、距离和命中影响。独立国服靶场已确认金色剑波、腰射和开镜弹道。分身在 4 秒边界消失时，最后一击可能缺少一次额外金色碎光，伤害仍结算。已在隐藏窗口中打开英文原生技能页、可滚动的双超能详情及六命说明。其他宿主的界面排版和资源可能不同。

感谢 [Project Lightkeeper](https://github.com/KIexster/Project-Lightkeeper) 对服务端、原生角色栏和 PC 端的贡献。双超能、技能联动、数值及翻译属于社区实验。详见[许可和署名](../../../NOTICE.md)。
