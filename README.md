# Altium PCB 中文 Skill

**v3.1**　用于 Codex 和 Altium Designer。输入板卡需求、器件手册或已有工程，从原理图和封装开始，检查布局、供电、射频与装配数据。贴片图沿用 [InteractiveHtmlBomForAD](https://github.com/lianlian33/InteractiveHtmlBomForAD)。

[安装与提示词](QUICKSTART.md) · [Skill 入口](SKILL.md) · [117 项检查清单](assets/knowledge/checks.csv) · [参考资料与适用范围](references/sources.md)

## v3.1 · 使用前更新，按需连接 AD

Windows 解压到下载目录，双击 [install-windows.cmd](install-windows.cmd) 一次。在 Codex 新会话使用 `$altium-pcb`。每次调用先[静默检查本仓库 main](references/updates.md)，有更新时同步整套 Skill 和两份封装索引。没有改动只查版本。断网或有个人修改时继续用本地副本，设置 `ALTIUM_PCB_OFFLINE=1` 可停用检查。

需要操作已有 AD 时，Skill 负责设计约束、差异核查与验收，MCP 负责读写工作副本。两个社区项目均为可选接入，按上游源码核对，尚未在 AD 实机验证。

| 选择 | 适用场景 | 第一次试用 |
|---|---|---|
| [salitronic/eda-agent](references/eda-agent.md) | 优先用于原理图、封装与 3D、布局布线、覆铜、DRC 和制造输出 | [只读配置](assets/mcp/eda-agent.toml)启用精简工具清单，先核桥接版本和活动板 |
| [coffeenmusic/altium-mcp](references/altium-mcp.md) | 修改单页、放置器件、局部试布、编译网表比较及 DRC | [限制工具的配置](assets/mcp/altium-mcp.toml)先查环境。布线显式预演，DRC 可能弹窗 |

[如何选择桥接和校验结果](references/ad-bridge.md) · 默认沿用 AD 和 InteractiveHtmlBomForAD，不自动安装第三方程序或更换 EDA 平台。

## 默认静默处理

先读已有资料，日常查库、审板、试排地孔和核对装配文件均可离线进行。仅需原生操作时复用已有 AD 会话。支持的子集、命令和限制见[静默工作流](references/quiet.md)。不自动启动 AD、打开报告、保存原工程或升级第三方软件。

| 规划阶段 | 本版合并交付 |
|---|---|
| 2.6 | [默认尺寸与布局](references/defaults.md)、[芯片居中等宽直出](references/launches.md)，核对偏心、过早转向、缩颈和绕行 |
| 2.7 | [本地增量数据库](references/library-db.md)覆盖独立库和集成库，分开记录焊盘、符号、模型与证据，支持[STEP 实测](references/step-probe.md) |
| 2.8 | [离线读板和原理图清点](references/quiet.md)，从快照生成双面预览、坐标、端点和改版差异 |
| 2.9 | [EMC、高速、模拟及安规](references/specialties.md)、[地缝合、铺铜、制造与装配成本](references/fabrication.md) |
| 3.0 | 局部移动、清线、补孔建议，[试用中的 AD 工作副本桥接及贴片图导出](references/ad-bridge.md)，[正式输出离线核验](references/release-check.md) |

工作流按 [Altium 26.12.2](https://www.altium.com/documentation/altium-designer/public-release-notes) 复核，标准版 build 9。原生 DelphiScript、OutJob 和 JScript 入口仍需 Windows AD 本机试验。脚本只在指定范围提议编辑，设计放行仍需核对真实重铺、网络、DRC、3D 和 CAM。

```sh
python -B scripts/quiet_board.py assets/quiet/example/demo.snapshot ../demo-check --intent assets/quiet/example/intent.json --quiet
```

在新目录生成 review.html 与 report.json。样板展示一处器件移动、两段线共缩短约 5.80 mm、36 个地孔候选和天线预留区。常规同域地先试 3 mm 中心距，局部可试 2 mm，普通孔径 / 外径最低 0.30 / 0.50 mm。实际间距由铜形、回流、隔离、结构和板厂能力决定。

## 开工

安装到用户目录或指定工程的方式见[开工指南](QUICKSTART.md)。新开 Codex 会话，输入以下需求并换成自己的参数。

> $altium-pcb 做一块 12 V 输入的无线采集板，3.3 V 供电，有 USB、SPI 存储和模拟输入。先看当前目录的手册与结构图，算电源和采样误差，给首个单元的逐脚接线。画顶底面分区，比较主控朝向，先试电源换流和最难的通道，核天线与机壳净空。最后按变体导出并核对交互贴片图。

第一轮会生成设计依据、计算和摆放方案。接入 Windows 上的 AD 且具备相应操作能力时可继续原生编辑和导出。只有离线资料时，可核对导出物、计算与设计记录，AD 操作单独标记待验证。

## 射频匹配与顶针测试

- [紧凑单端射频匹配](references/rf.md)默认先评估英制 0402，沿信号焊盘直通，分别核对芯片必需网络和天线调谐件。可用 [check_feed.py](scripts/check_feed.py) 检查单层馈线的 T 接、十字、断点和未经过的焊盘。
- [顶针接触区](references/silkscreen.md)按针头和套筒分别核余量。2.54 mm 针距、Ø1.60 mm 开窗是便于制作常见夹具的起点，实际尺寸以夹具和工艺要求为准。

## 自有库与方向检查

封装与 3D 模型优先使用 [zenghi/altium_lib](https://github.com/zenghi/altium_lib)。`python scripts/find_library.py RES_0603` 离线同时检索独立封装与 IntLib 中的 PCB 封装，独立库优先，同名候选按文件及子库成员分别列出。限定集成库可用 `python scripts/find_library.py SOP8 --source integrated --exact`。用前仍需核对正负极、首脚、编号绕向、3D、装配和贴片方向。确认没有适配项后再外查缺失部分。

[查库和方向验收](references/orientation.md) · [方向记录表](assets/project/orientation.csv) · [独立库索引](assets/knowledge/altium_lib.csv) · [集成库索引](assets/knowledge/altium_intlib.csv) · [当前索引版本与数量](assets/knowledge/altium_index.json) · [同步说明](references/library-db.md)

[GitHub Actions 自动同步](https://github.com/zenghi/altium_skill/actions/workflows/sync-library-index.yml)每小时第 17 分钟检查一次源库 main，发现更新时重建两表，测试通过后提交到本仓库 main。可在 Actions 里选择 **Run workflow** 手动刷新。新版 Skill 下次调用时拉取已发布的两份索引。源库原件和个人 SQLite 仍单独维护。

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

- [布线规则与几何检查](references/routing.md) 让普通芯片焊盘居中等宽直出，盘外至少 0.20 mm，优先 0.30 mm。按实际端点复查偏心、过早转向、缩颈和绕行。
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

基础命令只需 Python 3.9+ 标准库。直接读二进制和同步自有库另需 olefile 0.47，测量 STEP 另需 CadQuery/OCP。在本目录运行以下命令。Windows 上可将 `python` 换成 `py -3 -X utf8`。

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
