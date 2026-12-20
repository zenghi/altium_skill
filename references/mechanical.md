# Mechanical 1 · 板框与挖孔

**本 Skill 新板默认约定**　机械层 1（Mechanical 1，M1）专放成品 PCB 外形和内部贯穿铣空的轮廓，供结构复核和 InteractiveHtmlBomForAD 读取。图元中心线对应成品边界。已有工程先核实际层号、用途与输出配置，保留有效映射。遇到旧图、封装模型或尺寸占用 M1，先在副本分离并核对差异，禁止直接清空原层。

## 画什么，怎么落到实板

| 对象 | M1 上的表达 | AD 及生产依据 |
|---|---|---|
| 外边、圆角、异形边、从板边切入的缺口 | 由 Track 与 Arc 首尾相接形成完整外环。缺口并入外环 | Board Shape 定义实际板外形 |
| 内部开窗、贯穿挖孔、不与板外相通的异形铣槽 | 每个内孔一条独立闭合内环，按成品尺寸画 | 每处对应 Board Cutout，核对实际铣切数据 |
| 器件脚孔、定位钻孔、螺丝钻孔和焊盘长槽 | 按钻孔或槽孔建模，避免重复描成另一次铣切 | Pad 的 Hole、Slot、Plated 属性及 PTH/NPTH 钻铣输出。按工厂约定交付 |
| 禁走线、禁铜、天线净空、局部控深、V-cut | 分层管理，勿混入 M1 闭合边界 | Keepout、Polygon Pour Cutout、独立工艺层和深度说明分别处理 |

按[统一机械层表](layers.md)分层。板尺寸放 M2，V 槽放 M5，单独要求的铣刀路径放 M6。封装本体、装配、3D Body 和庭院分别用 M9/10、M11/12、M13/14 和 M15/16，封装尺寸另放 M21/22。尤其要查从外部库引入的机械层映射，避免在贴片图上出现一圈圈元件外形。

## AD 内操作

1. **先有板形时**，在 2D Layout 用 `Design → Board Shape → Create Primitives From Board Shape`。目标选 Mechanical 1，开启 **Include Cutouts**。保留成品边界中心线，关闭 **Route Tool Outline** 及 **Include layer stack regions**。如需补偿刀路，按板厂要求放到单独层。先检查已有轮廓，避免重复生成或误删其他线弧。
2. **先有 M1 或 DXF 时**，核图纸单位、原点和至少两个已知尺寸。只选外环，用 `Design → Board Shape → Define from Selected Objects`。再逐个单选内环，用 `Tools → Convert → Create Board Cutout from Selected Primitives`，或直接用 `Design → Board Shape → Define Board Cutout` 绘制。转换后确认 M1 线弧仍齐全，每段只保留一份。
3. **修改后重新同步**。M1 图元、Board Shape 和 Board Cutout 分别检查。逐环排查断点、重线、自交和意外相切。核中心位置、成品孔槽尺寸、内角半径、最窄板桥、铜到板边及安装公差。重铺、批量 DRC、3D 剖视和整板 STEP 合装确认真实空腔。
4. **输出时逐项复核**。按[插件步骤](ibom.md)将板框来源明确设为 Mechanical 1。用最终 Gerber 或 ODB++、NC Drill 及铣切文件在 CAM 复核。交给板厂一份明确的成品轮廓定义，避免把 M1 和已自动生成的板框叠成双线。贴片图显示完整仍须核钻铣与金属化。

例如，板边有一个 U 形缺口，中央有两个贯穿开窗，另有四个 NPTH 安装钻孔。M1 应有 **1 条含缺口的外环和 2 条内环**。实际板上应有对应的两个 Board Cutout。四个 NPTH 在钻孔文件中逐一核位。若开窗只有丝印或禁铜，必须补齐真实切板定义。

依据见 Altium [板框、挖孔及轮廓生成](https://www.altium.com/documentation/altium-designer/pcb/defining-board-shape)、[机械层](https://www.altium.com/documentation/altium-designer/pcb/mechanical-layers) 和 [焊盘与钻孔](https://www.altium.com/documentation/altium-designer/pcb/pads-vias)。
