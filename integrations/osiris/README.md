# Osiris · Model and native roster

[中文](#中文) · [Lab home](../../README.md) · [Osiris skill kit](../../README.md#osiris-on-the-practice-range)

The public practice build lets you switch between Osiris and Tan-2 without restarting. They share one native card. The server keeps their equipment and relic progress separate, and the optional PC renderer draws the Osiris model when he is deployed.

## Choose a starting point

| Goal | Guide and prerequisites | How to check it |
| --- | --- | --- |
| View the model without the game | [Standalone preview](../../profiles/h113/preview) with your own model and motion files | Watch the 12-second idle. Check the feather motion and the crystal breaking into 144 fragments. |
| Switch characters | [Practice roster](../../profiles/h113/roster) on the [89713ed server](https://github.com/KIexster/Project-Lightkeeper/tree/89713ed4c9ac79c00bde8b266a0b4f3935de156f/server) with matching CN data | In Characters → Overview, use the star by Tan-2's name. Check Q → Q on Osiris, then switch back and check Tan-2's abilities. |
| See the model in the game | [PC renderer](../../profiles/h113/lightkeeper) built from the [7c5bd18 loader](https://github.com/KIexster/Project-Lightkeeper/tree/7c5bd1898d095dcb9ac17c75a05afdc2039a0f81/loader), plus the two steps above | Launch the prepared practice profile with `--graphics113`. Check both directions and switch to a third character. Only the deployed Osiris should use the replacement model. |

If the skills change but the body stays the same, check the renderer and its [local model inputs](../../profiles/h113/model_build). If the model changes but the portrait still says Tan-2, that is expected in the public build. It retains the native portrait and title and disables shared-card upgrades and equipment changes. The private V12 interface and progression changes are separate.

[Idle and materials](../../profiles/h113/presentation) · [Rendering code](../../profiles/h113/render) · [Roster tests](../../profiles/h113/roster/test_roster.py)

## 中文

奥西里斯和谭 2 号可以在靶场里来回切换，无需重启。公开版共用一张原生卡面，服务端分别保存两人的装备与遗物进度。另装 PC 渲染组件后，奥西里斯出战时才能看到专属模型。

| 想体验的内容 | 需要准备 | 验证方法 |
| --- | --- | --- |
| 独立预览模型 | 按[预览指南](../../profiles/h113/preview)准备自己的模型和动作文件 | 看完 12 秒待机，检查羽毛飘动和掌心晶体解离成 144 片的效果。 |
| 原生角色栏切换 | [共用卡面测试档](../../profiles/h113/roster)、[89713ed 服务端](https://github.com/KIexster/Project-Lightkeeper/tree/89713ed4c9ac79c00bde8b266a0b4f3935de156f/server)与匹配的国服数据 | 在角色总览点击谭 2 号名字旁的星标，试一次奥西里斯的 QQ 火凤，再切回来检查谭 2 号技能。 |
| 游戏内显示模型 | 完成前两项，再用 [7c5bd18 加载器](https://github.com/KIexster/Project-Lightkeeper/tree/7c5bd1898d095dcb9ac17c75a05afdc2039a0f81/loader)构建 [PC 渲染组件](../../profiles/h113/lightkeeper) | 启动测试档时加上 `--graphics113`。两人来回切换，再换到第三名角色，只有奥西里斯出战时应显示该模型。 |

技能已换但模型没变时，先检查渲染组件和[本地模型文件](../../profiles/h113/model_build)。模型已换但头像、名字仍显示谭 2 号，属于公开版的已知限制。公开版暂时关闭了共用卡面的养成与换装操作，本机 V12 的专属界面和养成功能尚未发布。

[待机与材质](../../profiles/h113/presentation) · [渲染源码](../../profiles/h113/render) · [切换测试](../../profiles/h113/roster/test_roster.py)
