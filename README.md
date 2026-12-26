# Kaiser Sim-Workstation 01

台式具身操作微工位，单位为米，世界坐标 Z 向上，前方为 −Y。石材台面宽 1.08 m、深 0.62 m，顶面位于 0.82 m。标定相机、机械姿态、仿真碰撞体和商业摄影均使用同一套结构参数。

![旗舰工位](renders/01_workstation_hero.png)

## 离线复现

已验证的环境为 Windows、Blender 4.5.18 LTS、Cycles OptiX、Python 3.12 虚拟环境、MuJoCo 4.2.0、NumPy 2.5.5 和 Pillow 13.0.0。Blender 使用内置 Python、NumPy 与 pxr。项目不下载依赖、字体、贴图、模型或环境光资源。

在项目根目录打开 PowerShell。设定当前会话的 `$env:BLENDER_EXE` 为 Blender 可执行文件，`$env:KAISER_RENDER_STATE` 为本机共享渲染状态目录。如果 Blender 已在 PATH 中，可省略下列命令的 `-Blender` 参数。

```powershell
.\scripts\reproduce.ps1 -Blender $env:BLENDER_EXE
```

该命令依次执行三套资产构建、三轮 MuJoCo 测试、72 帧导出、棚拍、拼图和全量回读。它会更新同名产物，临时 EXR、棚拍底片及本次运行缓存位于 `work/`。每批 Cycles 渲染前检查共享目录的 `gpu_render.lock`、`render_queue.json` 活动槽和正在运行的 Blender，按顺序使用一张显卡。共享目录只读。若单独调用渲染脚本，也要先检查机器上的渲染槽。

### 单步操作

```powershell
$B = $env:BLENDER_EXE
$F = @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python')
$P = '.\.venv\Scripts\python.exe'
foreach ($v in 'v1_nordic_slate','v2_warm_walnut','v3_lab_brushed') {
    & $B @F scripts/build_workstation.py -- --variant $v --state closed --export-all
    & $P -B scripts/verify_mujoco.py --variant $v
}
& $B @F scripts/export_synthetic_dataset.py -- --samples 32 --no-sheet
& $B @F scripts/render_showcase.py -- --samples 160 --no-sheet
& $P -B scripts/sheets.py
& $B @F scripts/verify_workstation.py -- --full
```

以下命令可单独检查打开的烤箱、两幅真值与一幅低采样棚拍。预览会更新同名工作底片，使用正式采样重新生成后再拼图。

```powershell
& $B @F scripts/build_workstation.py -- --state door_rack_open --out-blend work/open.blend
& $B @F scripts/export_synthetic_dataset.py -- --variant v1_nordic_slate --state door_rack_open --cams 0 5 --no-sheet
& $B @F scripts/render_showcase.py -- --preview --only hero --no-sheet
& $B @F scripts/verify_workstation.py -- --geometry-only
```

三种姿态为 `closed`、`door_rack_open`、`drawers_open`。构建脚本默认闭合。指定姿态写入原生场景与可视交换文件，URDF 与 MJCF 始终使用关节零位定义。打开自定义姿态时建议另取 `--out-blend` 文件名，避免覆盖标准版本。选择 `--export-all` 会更新该变体整套标准交换文件。单独渲染时省略 `--no-sheet` 会调用项目虚拟环境自动制图。

## 设计和工程入口

| 文件 | 职责 |
| --- | --- |
| `scripts/spec.py` | 变体名、姿态、语义表、原点、关节限位与驱动参数 |
| `scripts/fabrication.py` | 板件、圆角框、扫管、车削、倒角、集合与机械限位 |
| `scripts/finishes.py` | 原生着色节点，生成金属拉丝、木纹、水磨石、釉面和透射材质 |
| `scripts/cabinet.py` | 踢脚、箱板、导轨、两套空心抽屉、台面与后挡 |
| `scripts/oven.py` | 壳体、通风槽、双层玻璃门、加热管、风扇、托盘、烤网和几何数码管 |
| `scripts/props.py` | 杯、壶、调料罐及固定随机种子的颗粒 |
| `scripts/build_workstation.py`、`scripts/exchange.py` | 原生构建、惯量积分、双网格与各格式输出 |
| `scripts/studio.py`、`scripts/render_showcase.py` | 标定、打光、产品轮廓、接触阴影和拆解摄影 |
| `scripts/export_synthetic_dataset.py`、`scripts/sheets.py` | 真值通道、射线核对与拼图 |
| `scripts/verify_mujoco.py`、`scripts/verify_workstation.py` | 动力学、拓扑、运动间隙、交换格式与磁盘回读 |
| `scripts/reproduce.ps1` | 顺序执行和错误退出 |
| `scripts/pack_release.py` | 按清单打包并读取 ZIP 全量校验摘要 |

![结构变体](renders/05_variants_comparison.png)

- `v1_nordic_slate` 采用岩灰面板、浅色水磨石、香槟金长拉手、单层烤网与陶土橘杯。
- `v2_warm_walnut` 每扇抽屉有 57 根竖向木条。洞石台面搭配奶油色圆角双窗框、弯管拉手、24 mm 高脚和鼠尾草绿杯。
- `v3_lab_brushed` 采用金属加强板、玄武岩、双侧铜色鳍片、粗滚花旋钮、双层连动烤网、分段握把与钴蓝杯。

## 交付目录

- `exports/sim_workstation_<variant>.blend` 保存可编辑原生网格、修改器、分组、相机及灯光。选择对应同名空物体沿允许的轴操作。
- `exports/sim_workstation_<variant>.usd` 带刚体、碰撞、质量、关节和重力场景。`.glb` 供可视预览。程序着色的高保真版本保存在原生文件中，交换格式的预览材质可能简化。
- `exports/urdf/workstation_<variant>.urdf` 使用相对引用。`meshes/visual/` 按连杆与表面分组，`meshes/collision/` 每个凸片独立。移动文件时保留两级目录。
- `exports/mujoco/workstation_<variant>.xml` 与 URDF 共用视觉 OBJ，碰撞采用独立基本体。加载时保留相邻的 `urdf/`。三件自由道具的质量、质心和对角惯量记录在 `inertia_<variant>.json`。
- `exports/mujoco_verification*.json`、`exports/mujoco_trace.csv`、`exports/workstation_verification.json` 保留测试证据。
- `exports/dataset/<variant>/<state>/cam_00` 至 `cam_07` 各包含六个文件。
- `renders/` 含七张 1920 × 1080 PNG，依次为工位、白底烤箱、拆解图、关节姿态、变体、真值对照及物理测试。
- `BENCHMARK_REPORT.md` 记录实测值、验证边界和复核事项。
- 完成复验后运行 `.\.venv\Scripts\python.exe -B scripts/pack_release.py` 重建 `Kaiser-Sim-Workstation-01.zip`。压缩包包含上述交付件和 `SHA256SUMS.txt`。清单使用相对路径，不打包工作缓存、版本库或虚拟环境。

## 仿真约定

| 关节 | 正向 | 行程 |
| --- | --- | --- |
| `oven_door_joint` | +X 转动 | 0 至 1.43 rad |
| `oven_rack_joint` | −Y 平移 | 0 至 0.16 m |
| `upper_drawer_joint`、`lower_drawer_joint` | −Y 平移 | 0 至 0.26 m |
| `knob_temperature_joint`、`knob_mode_joint`、`knob_timer_joint` | −Y 转动 | 0 至 4.71239 rad |

MJCF 的位置驱动器使用去掉 `_joint` 的名称。先开门再拉烤网，先退网再关门。USD 的角限位使用度。柜体、炉腔和抽屉盒采用分离薄板，烤网的杆件使用独立窄碰撞条。道具采用自由关节，接触代理由圆柱与盒体近似。质量以求值三角面和材料密度做有符号四面体积分，平行轴移回质心，输出连杆坐标系内对角分量。颗粒随罐运动，门、抽屉和烤网采用工程估计惯量。

## 真值读取

![通道对照](renders/06_ground_truth_passes_sheet.png)

| 文件 | 数值与坐标系 |
| --- | --- |
| `rgb.png` | 640 × 480，sRGB，AgX 显示变换，32 次采样及 OptiX 降噪 |
| `depth_mm.png` | 单通道 uint16，1 表示 1 mm，0 为背景 |
| `depth_m.npy` | float16 米制距离，0 为背景 |
| `normal.png` | 世界空间 XYZ，解码为 `rgb / 127.5 - 1`，按掩码忽略背景 |
| `seg_mask.png` | uint16 语义部件实例，背景 0，同一部件的多个网格共用 ID |
| `meta.json` | 内外参、七个 qpos、自由道具位姿、可见实例、闭区间像素框、面积及射线检查 |

针孔相机朝 +Z，X 向右，Y 向下。像素采样中心为 `(u+0.5, v+0.5)`。根据 K 计算 `r = inv(K) @ [u+0.5, v+0.5, 1]`。Cycles 轴向深度乘以 `norm(r)` 后得到存储的射线距离 D。重建时使用 `P_cam = D * r / norm(r)`，再用 `T_c2w` 变换到世界。透射表面按第一命中面记录距离和 ID。RGB 能看到透明表面后方的物体。深度和 ID 不做抗锯齿混色，法线来自 Cycles Normal 通道并归一化。定量测量请用原始数据，四联图为可视化。

## 原创与权利声明

本工程的造型、几何生成、程序材质、关节配置、测试和图像编排均在本项目中独立编写。未引入外部模型、贴图、字体文件或既有项目代码。数码显示由几何线段组成。图表采用本机 Pillow 内置字形。项目作者保留原创成果的全部可主张权利，未授予第三方再分发许可。运行工具及其依赖各自保留原许可，不随工程分发。
