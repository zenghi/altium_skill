# Altium PCB 中文 Skill

**v2.5.1**　用于 Codex 和 Altium Designer。输入板卡需求、器件手册或已有工程，从原理图和封装开始，检查布局、供电、射频与装配数据。贴片图沿用 [InteractiveHtmlBomForAD](https://github.com/lianlian33/InteractiveHtmlBomForAD)。

[安装与提示词](QUICKSTART.md) · [Skill 入口](SKILL.md) · [87 项检查清单](assets/knowledge/checks.csv) · [参考资料与适用范围](references/sources.md)

## 开工

将含 `SKILL.md` 的目录命名为 `altium-pcb`，放到 `~/.agents/skills/` 或项目的 `.agents/skills/`。从 GitHub 下载源码 ZIP 时，先找到真正含有 `SKILL.md` 的那一层目录。已有版本先备份。新开 Codex 会话，输入以下需求并换成自己的参数。

> $altium-pcb 做一块 12 V 输入的无线采集板，3.3 V 供电，有 USB、SPI 存储和模拟输入。先看当前目录的手册与结构图，算电源和采样误差，给首个单元的逐脚接线。画顶底面分区，比较主控朝向，先试电源换流和最难的通道，核天线与机壳净空。最后按变体导出并核对交互贴片图。

第一轮会生成设计依据、计算和摆放方案。接入 Windows 上的 AD 且具备相应操作能力时可继续原生编辑和导出。只有离线资料时，可核对导出物、计算与设计记录，AD 操作单独标记待验证。

## 射频匹配与顶针测试

- [紧凑单端射频匹配](references/rf.md)默认先评估英制 0402，沿信号焊盘直通，分别核对芯片必需网络和天线调谐件。可用 [check_feed.py](scripts/check_feed.py) 检查单层馈线的 T 接、十字、断点和未经过的焊盘。
- [顶针接触区](references/silkscreen.md)按针头和套筒分别核余量。2.54 mm 针距、Ø1.60 mm 开窗是便于制作常见夹具的起点，实际尺寸以夹具和工艺要求为准。

## v2.5 · 自有库与方向检查

封装与 3D 模型优先使用 [zenghi/altium_lib](https://github.com/zenghi/altium_lib)，分别核对，有缺项时先查库内 IntLib，确认无适配项后才外查缺失部分。 运行 `python scripts/find_library.py RES_0603` 检索独立封装库。已建立 22 个 PcbLib 的 1,331 条记录索引，同名候选按来源分别列出。使用前核对正负极、首脚、编号绕向、3D、装配和贴片方向。

[查库和方向验收](references/orientation.md) · [方向记录表](assets/project/orientation.csv) · [自有库索引](assets/knowledge/altium_lib.csv)

## 机械层和阻容感模型

| 板级单层或顶 / 底层对 | 用途 |
|---|---|
| M1、M2 | 板框与贯穿挖孔、板级尺寸 |
| M9 / M10 | 封装本体外框 |
| M11 / M12 | 装配轮廓、1 脚与极性 |
| M13 / M14 | STEP 或简化 3D Body |
| M15 / M16 | 装配庭院 |
| M17 / M18、M19 / M20 | 装配位号、可选参数 |
| M21 / M22 | 封装尺寸标注 |

[完整层表与旧库迁移](references/layers.md) · [层表 CSV](assets/knowledge/mechanical_layers.csv) · [阻容感模型核对](references/rlc.md) · [历史模型索引](assets/knowledge/rlc_catalog.csv)

- **历史三库仅供旧项目比对**。已核对 PCB_PassiveRes、PCB_PassiveCap 和 PCB_PassiveInd 的 23 个条目、21 个内嵌 STEP。IND_1008 与 IND_0805 共用模型，IND_1206 和 IND_1210 仅见模型，单列复核。旧 M14/M15 不直接套用新层号。

- **Mechanical 1 默认专放板框和贯穿挖孔轮廓**。板边缺口并入外环，内部开窗逐孔闭合。核对 AD 真实板形、贴片图选层与加工数据，详见[板框与挖孔](references/mechanical.md)。
- **每个实体封装至少有一个 3D 模型**。优先使用匹配的标准模型或料号 STEP，缺失时按手册建立简化 3D Body。小阻容、排针和其他手焊件均需覆盖。详见[建模与复核](references/library.md)。
- [3D 登记检查与 STEP 生成](references/models.md) 可检查清单缺项，并按尺寸输出简单的矩形包络。复杂结构仍需按实际图纸核对。[查看合成 STEP 示例](assets/models/example/DEMO_R.step)。

## 布线和功能丝印

![焊盘出线与转角的正确和错误示例](assets/routing/example/exits.svg)

- [布线规则与几何检查](references/routing.md) 让信号居中直出，电源优先等宽引出。按实际端点复查偏心、过早转向、缩颈和绕行。
- 普通机械通孔默认采用 **0.30 / 0.50 mm**（AD 孔径 / 焊盘外径），两项都是设计下限。优先选板厂常规无附加费工艺，板厂要求更大时从严。
- [电源过孔比较](references/power-vias.md) 用实际层跨与孔铜估算并孔、增径后的直流压降，并列出制造与温升复核项。
- [测试点与排针丝印](references/silkscreen.md) 逐个核对调试孔和测试点，通孔排针逐针标功能。检查首针、TX/RX、供电和地，另查装后遮挡。支持从 InteractiveHtmlBomForAD 的 HTML 列出双面文字。

## 先用一个布局问题试试

![采集板顶视分区示意，四根 SPI 线需要 1.00 mm 通道，示例中仅有 0.86 mm](assets/placement/example/floorplan.svg)

这块虚构采集板的 USB 连接器已经固定。按实际引脚组的去向比较四种摆法，先试主控逆时针 270°。下方的测试焊盘让 SPI 通道少了 0.14 mm。移开它之后，还要复查探针可达性、回流与真实扇出。详见[摆放推导](references/placement.md)和[分组记录](assets/placement/example/layout.csv)。

## 设计和审查

| 任务 | 可以交付的内容 |
|---|---|
| [原理图](references/schematic.md) · [电路实例](references/circuits.md) · [端点比较](references/netcheck.md) | 分页、逐脚连接、启动和掉电状态、最坏值计算、网表差异 |
| [封装与 3D](references/library.md) · [引脚核对](references/pins.md) | SchLib 与 PcbLib 映射、焊盘与工艺层、STEP 对齐和结构核查 |
| [整板布局](references/placement.md) · [坐标检查](references/placement-check.md) | 固定件、主控朝向、去耦两端、密脚试布、热源、双面装配和测试空间 |
| [电源芯片布线](references/power-layout.md) · [往返压降](references/power-path.md) | 同步和异步 Buck、Boost、四开关升降压、LDO 五款实例，逐一核换流、驱动、采样与温升 |
| [天线](references/antenna.md) · [射频与阻抗](references/rf.md) · [S11](references/s11.md) | 分层及机壳净空、馈线参考面、微带与 GCPW 初算、匹配候选和 VNA 全频带复核 |
| [AD 工程与发布](references/design.md) · [交互贴片图](references/ibom.md) · [装配对账](references/assembly.md) | 规则、ECO、DRC 与 CAM 核查流程，按位号核 HTML、BOM、装配面、DNP 和贴片坐标 |

## 离线自测

只需 Python 3.9 及以上版本的标准库。在本目录运行以下命令。Windows 上可将 `python` 换成 `py -3 -X utf8`。

```sh
python -B scripts/selftest.py
python -B scripts/check_layers.py assets/layers/example/board.csv
python -B scripts/check_layers.py assets/layers/example/library.csv --library
python -B scripts/find_library.py RES_0603
python -B scripts/check_models.py assets/models/example/parts.csv assets/models/example/models.csv --rlc assets/models/example/rlc.csv
python -B scripts/check_routing.py assets/routing/example/pads.csv assets/routing/example/tracks.csv
python -B scripts/check_silkscreen.py assets/silkscreen/example/expected.csv assets/silkscreen/example/actual.csv
python -B scripts/plan_review.py --topics power,mcu,usb,analog,rf
python -B scripts/check_placement.py assets/placement/example/constraints.csv assets/placement/example/actual.csv
```

[开工指南](QUICKSTART.md) 提供生成新项目目录、比对网表和计算压降的命令。随附公开标准库的核对索引与合成测试样本，不含客户项目、Altium 软件或第三方插件。工具根据所给数据做局部检查。量产前仍需用具体料号手册、板厂叠层与工艺、AD 工程、实际装配文件和实测结果确认。
