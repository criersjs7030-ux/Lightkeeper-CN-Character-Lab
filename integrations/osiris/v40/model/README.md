# V40 model build

Use a private copy of the [H113 preview](../../../../profiles/h113/preview) built from your own Virtue3d #2 package and the matching CC0 motions. Keep the preview's `rig/` and `source/` directories. See the [converter guide](../../../../profiles/h113/model_build) for the optional reference pose and credits. No avatar, game data or generated mesh is distributed here.

Run from the lab root in an **x64 Visual Studio 2022 developer PowerShell** with Python 3.12+, the Windows SDK and Blender 4.5 LTS. Blender supplies NumPy and the BVH module. The atlas compiler uses the Windows Imaging Component. Allow about 1 GB of free scratch space and several GB of free RAM.

```powershell
$model = "integrations/osiris/v40/model"
$roster = "../FreshRoot/local/roster113"
$blender = (Get-Command blender.exe).Source
python -I -B "$model/build.py" --preview ../OsirisPreview --output $roster --blender $blender
python -I -B "$model/build.py" --output $roster --check
```

Replace `../FreshRoot` with your isolated V40 root. If Blender is outside PATH, assign its absolute filename to `$blender`. If the four original 8192² PNGs are in a separate directory, append `--textures PATH` to the build step. The expected filenames are `atlas.png`, `normal.png`, `emission.png` and `ao.png`. The installed V12 practice folder alone contains only the smaller runtime textures.

The script copies five V12 rig files to `model_v8/rig` under the output folder, then adds the following files. It refuses to overwrite existing model outputs. The renderer supplies its own V40 motion headers.

| Local path under the roster | Bytes | Purpose |
| --- | ---: | --- |
| `native16/hd/full8192.bin` | 310,712,196 | Three tiled texture layers with seven mip levels and shared blocks |
| `native16/hands/gloves.dat` | 2,671,964 | 32,631 first-person vertices with separate arm, leg and left-hand index lists |
| `native16/suite23/studio20.dat` | 5,501,048 | 65,761 display vertices, local ambient occlusion and a procedural book |

Both standalone and reference actors passed local regeneration with Blender 4.5.14 and MSVC. The standalone actor has a slightly different stance. The builder balances two interior edge splits so the shader's material boundaries still match. The reference build reproduced the three lab files byte for byte. Different floating-point implementations can affect the mesh digests. The checker verifies headers, index bounds, skin weights, file sizes and the exact packed atlas. This check does not launch the game.

| File | Standalone SHA-256 | Reference SHA-256 |
| --- | --- | --- |
| Atlas | `dcc2aa74a916e65960cf5d70f287df69d6497ad0b20ee05aec547f8fd0490326` | Same |
| Gloves | `72855cfa7aa354695c322bb20600a08cd215cf76c52e8e1f033e1e8d4afc0a27` | `97082dfa609cc3c303ef404f00e8195412a229df8a879e29859b931696608efb` |
| Display | `1033d0c11e5dc0dffb8ff4d5ac27cba6fcfd125f5fd7470b96c31dae91c93afe` | `7fc624a9d6e1e06a8250b8abebca6dc5eecc939bac844a395425d3bc36530c17` |

## 中文

先用自己的模型包构建[独立预览](../../../../profiles/h113/preview)，保留 `rig/` 和 `source/`，再运行上面的两条 Python 命令。第一条将五个基础文件复制到独立测试目录，生成 8K 材质、第一人称手套网格和带书本的展示网格。第二条只读校验。请把 `$roster` 指向独立 V40 测试环境的 `local/roster113`，不要把生成物提交到仓库。旧版已安装目录只有缩小后的运行时贴图，仍需预览工程里的四张原始 PNG。
