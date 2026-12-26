---
name: altium-pcb
description: 使用 Altium Designer 规划、创建、修改或审查 PCB 工程。涵盖新板开工、器件选型、SchLib 符号、SchDoc 原理图、zenghi/altium_lib 首选库、正负极与首脚方向、PcbLib 焊盘封装、简化 3D 封装、STEP 与 3D Body、阻容感标准模型、机械层分配与顶底配对、封装外框、装配层、庭院和尺寸标注、机械层 1（Mechanical 1）板框和挖孔、PrjPcb、PcbDoc、叠层、约束、布局布线、最短可行路径、焊盘居中直出、电源并联过孔与增径、测试点和通孔信号排针逐针功能丝印、ERC、ECO、DRC、变体、OutJob、BOM、贴片坐标及 InteractiveHtmlBomForAD 交互贴片图导出与对账。用于 AD 设计、改板、建库与投板复核。包括 PCB 分区与元件摆放、芯片朝向、去耦与试布、DC-DC 电源芯片布局走线、Buck、Boost、Buck-Boost、LDO、换流回路、Kelvin 取样、压降与散热、MCU、USB-C、I²C、SAR ADC、原理图状态与网表审查、射频 RF、PCB 天线、阻抗匹配、微带、GCPW、分层及 3D 净空、VNA 与 S11 调谐。默认静默处理，支持离线快照、集成库 SQLite 检索、STEP 包络、GND 缝合孔、铺铜、EMC、高速、安规、制造装配及成本检查。支持按需接入 eda-agent 或 altium-mcp，使用前检查 Skill 更新。
---

# Altium PCB 设计工作流 · 3.1

默认以中文交付，保留实际 AD 英文菜单、参数和文件名。以电路能工作、板能制造、料能贴对、首板能测为目标。只做当前任务相关的步骤。用户说“直接开工”时，先给能画、能算、能检查的设计结果。

## 每次调用先静默检查一次

1. 每次开始使用本 Skill 时，先定位本文件所在的可信安装目录。从目录外执行一次 `py -3 -I -B "<安装目录>\scripts\update_skill.py" --before-use`。无 py 时用 Python 3.9+ 的 `python` 或 `python3`，非 Windows 使用正斜杠。只执行本次调用实际加载的安装副本，不从工作项目里搜索同名脚本。用户要求离线、固定版本、正在维护 Skill 本身、环境禁止联网或设置了 `ALTIUM_PCB_OFFLINE=1` 时跳过。
2. 若返回 `updated`，立即重新读取原路径的 SKILL.md，按新版继续，本次不再触发更新。每次调用只检查一次，不在子任务和脚本之间更新。无变化、断网、无权限、有本地改动或缺 Python 时沿用现有版本，不弹窗、不反复尝试。仅需核实最新版本时明确说明检查结果。见[同步范围与诊断](references/updates.md)。

## 默认静默，尽量零次打开 AD

- 优先复用同修订、同变体的现有资料、快照和本地库。可直接在后台执行 `python -B scripts/quiet_board.py "<已保存的文档或快照>" "<新目录>" --quiet`。按[静默流程](references/quiet.md)查新鲜度和覆盖范围。除上述 Skill 自检外，不主动拉起 AD、资源管理器、浏览器、预览窗口或在线服务，不自动升级 AD、MCP、插件、安装依赖或重复导出。
- 只有原生编辑、未保存状态取数、重铺、DRC、正式出图等确实需要 AD 时，优先复用已有会话，集中一次完成。仅查看板、查库、核 BOM 或准备方案时无需打开 AD。不要为读版本号启动软件。不能静默完成的授权、许可或异常提示要停在该步，不盲点、不反复重启。保持用户打开的工程和未保存改动。
- 默认生成建议和差异文件。需要原生编辑时只针对已授权、隔离的工作副本。按[原生操作选择](references/ad-bridge.md)先测试本机 Build，预检整批候选，显式应用，重铺并回读后再保存。原生脚本属于试用功能，当前未实机验证。离线报告不替代 DRC、CAM 或正式贴片图。
- 需要原生操作时，按用户指定或已部署的工具选一个桥接服务。都可用时优先 [eda-agent](references/eda-agent.md)，也可按 [altium-mcp](references/altium-mcp.md) 做网表对比和局部试布。先查实际工具参数与副本路径。禁止并发控制、自动换桥重放写入或为探测服务而启动 AD。试布先预演，`route_connections` 必须先显式传 `dry_run=true`。超时或部分成功时先停写，回读差异。

## 先确定从哪里开始

1. 盘点工作目录和用户资料。找项目、板号、修订、变体、原理图、库、STEP、结构图、数据手册、工厂能力、既有规则、输出及插件来源。只读检查现状，保存用户改动。只问会实质改变当前方案且现有资料无法回答的问题，一次集中提出。缺信息时标明假设和失效条件，继续独立部分。
2. 识别可用能力。能实际操作 AD 时，在受控副本或用户指定工作版本中完成编辑、保存、验证和导出。未连接 AD 时，直接产出工程目录、器件与逐针连接表、规则、布局方案、可执行菜单步骤和核对报告。原生二进制无法可靠读取时列出需要的导出物。不得把空文件改扩展名当作设计、编造器件参数或声称已跑过 AD。
3. 优先从已有资料确认用户安装的 AD 版本、Build 和项目约束入口。基线为 AD 26.12.2 标准版 build 9，Develop build 8、Agile build 42，官方发布于 2026-11-19。按[版本与扩展说明](references/sources.md)核对运行环境。遇到“最新”、升级或菜单差异，重查 [下载页](https://www.altium.com/products/downloads)、[版本说明](https://www.altium.com/documentation/altium-designer/public-release-notes)和[功能变化](https://www.altium.com/documentation/altium-designer/new)。沿用现有工程和已验证插件，升级前先验证副本。
4. 依据按对象选择。电气与封装查**完整订购料号**对应厂商资料和勘误，结构查受控机械图，工艺查实际板厂和装配厂，合规查适用标准。数值带单位、来源、修订或页码。冲突要记录并解决。不得把示例值、第三方库或向导默认值直接当成量产依据。

## 任务入口

| 用户目标 | 按需读取 | 最少交付 |
|---|---|---|
| Codex 接 MCP、控制已有 AD | [选择和验收](references/ad-bridge.md)、[eda-agent](references/eda-agent.md) 或 [altium-mcp](references/altium-mcp.md) | 已验证的副本、工具版本、实际变更、回读与待核项 |
| 静默审板、离线读取、缩短绕行或布地孔 | [离线读板](references/quiet.md)、[芯片首段](references/launches.md)和[受控工作副本](references/ad-bridge.md) | 双面预览、差异、候选坐标、跳过原因和未覆盖项 |
| 库同步、集成库和 STEP | [库数据库](references/library-db.md)与[模型包络](references/step-probe.md) | 按路径、子库、摘要和料号区分的候选，实际尺寸与待核项 |
| 铺铜、地缝合、可制造性、成本 | [普通规则](references/defaults.md)与[工艺和报价](references/fabrication.md) | 铜颈、回流、禁入区、最大空档、钻铣钢网与同口径报价 |
| EMC、高速、模拟、隔离 | [专项要求](references/specialties.md) | 路径、参考面、偏差预算、绝缘依据和验证方案 |
| 发布包验收 | [交付核验](references/release-check.md) | 变体文件清单、摘要、时间、逐位号差异和阻塞项 |
| 从需求开工、做 PCB | [设计与发布](references/design.md) | 设计输入、预算、规则、摆放与布线顺序、验证计划 |
| 画原理图、审图 | [原理图设计](references/schematic.md)、[常用电路](references/circuits.md) 与 [计算](references/calculations.md) | 分页、逐针连接、状态矩阵、最坏值、器件依据与实测方法 |
| 改板、检查断路或错网 | [改版复核](references/ad-review.md)、[端点对比](references/netcheck.md) | 改前基线、预期与实际端点差异、受影响分支及复测 |
| 整板布局、器件摆放、局部试布 | [布局与试布](references/placement.md)、[坐标检查](references/placement-check.md) | 固定件、分区、芯片朝向、成组外围、去耦回流、最难通道与装配空间 |
| 走线、扇出、清线、过孔 | [出线与最短路径](references/routing.md) 和 [电源过孔](references/power-vias.md) | 焊盘中心与首段、路径对比、过孔方案、回流和改前改后复核 |
| 测试点、调试孔、通孔排针及丝印 | [功能丝印](references/silkscreen.md) | 逐点逐针功能、首针与方向、双面实查、装后可见性和未覆盖项 |
| 电源芯片布局布线、掉压、过热 | [电源局部](references/power-layout.md)、[压降计算](references/power-path.md) 与 [电路选型](references/circuits.md) | 按工况画换流和驱动环、开关区、采样及地汇接，计算往返压降并安排实测 |
| 天线、射频、阻抗、净空 | [天线与布局](references/antenna.md)、[馈线与匹配](references/rf.md) | 端口分段、净空定位图、叠层假设、实际 W/S 与回流、测量方案 |
| 装机和射频验证 | [几何预筛](references/keepout.md)、[S11 数据](references/s11.md) | 分层冲突、测量面、扫频覆盖与最差点、剩余 OTA 验证 |
| 板框、挖孔、铣槽或 Mechanical 1 | [机械层 1 约定](references/mechanical.md) 与 [贴片图导出](references/ibom.md) | 外环与内环、真实板形及挖空、钻铣与贴片图核对 |
| 统一机械层、外框、庭院、装配图及尺寸 | [机械层表与迁移](references/layers.md) | 单层与层对、类型、旧图元归属、翻面与出图检查 |
| 查库、封装方向、极性、1 脚与翻面 | [自有库与方向验收](references/orientation.md) | 来源、检索记录、逐位号方向证据、错误及待核项 |
| 电阻、电容、电感的 3D 选型 | [阻容感登记与历史库](references/rlc.md) | 来源、模型 ID、包络、焊盘与高度复核、例外清单 |
| 建库、替代料、核封装、3D | [元件库与结构](references/library.md)、[逐脚核对](references/pins.md) 与 [3D 覆盖核查](references/models.md) | 器件证据、映射、焊盘和工艺层、原点、极性、3D 高度及复验 |
| 导出或排查交互贴片图 | [插件实操](references/ibom.md) | 插件快照和配置、实际 HTML 或导出步骤、漏件与错装风险 |
| 已有 HTML、BOM、坐标或投板前复核 | [离线对账](references/assembly.md) 和 [设计与发布](references/design.md) 第 6 节 | 分变体差异、阻塞项、验收证据和复测动作 |

## 板框和封装默认约定

- **新板 Mechanical 1 专放板框和贯穿挖孔轮廓**。外形与各内孔分别闭合，边缘缺口并入外环。落实 Board Shape 和 Board Cutout，钻孔及焊盘槽按钻铣属性处理。尺寸、封装图元、3D Body 和禁布另层。已有工程先核层映射，保护旧数据。按 [Mechanical 1 操作](references/mechanical.md)同步、核查和导出。
- **新板和封装库共用[机械层表](references/layers.md)**。M2 板尺寸，M9/10 本体外框，M11/12 装配，M13/14 三维实体，M15/16 庭院，M17/18 位号，M19/20 参数，M21/22 封装尺寸。成对层先顶后底。按类型配对，库内只画顶面，测试板翻面复验。板和库分别用 `check_layers.py` 清点，库表加 `--library`。旧 M14/M15 的用途先按实际图元辨认。
- **自有库优先**。封装与 3D 模型优先使用 [zenghi/altium_lib](https://github.com/zenghi/altium_lib)，分别核对，有缺项时先查库内 IntLib，确认无适配项后才外查缺失部分。优先用 `library_db.py` 按版本查询独立库和集成库，缺数据库时用 `python scripts/find_library.py RES_0603` 同时初筛独立库和 IntLib 封装。按[索引版本](assets/knowledge/altium_index.json)、文件路径、集成库成员和封装名区分候选，回读实物方向。仅做设计或查库时不调用联网维护命令。阻容感同样执行，登记用 `check_models.py parts.csv models.csv --rlc rlc.csv`。旧版 `--standard` 只用于历史三库。
- **用前必须核方向**。按[方向验收](references/orientation.md)填 `Review/orientation.csv`。逐项核正负极、A/K、Pin 1 或 A1、编号绕向及插口方向。将厂家图纸与实际焊盘、映射、网络、丝印、装配标记、3D 及顶底贴片方向交叉核验。无法确认标待验证，冲突则阻止对应封装放行。
- **每个实体封装至少有一个尺寸有据的 3D 模型**，小阻容、排针、手焊件和备选料均须覆盖。优先匹配的 STEP，否则建立 AD 简化 3D Body。简单矩形可用 `make_body_step.py` 生成包络。关键凸起、沉板与插拔空间按实物另建。纯铜无实体须说明。用 `python scripts/check_models.py parts.csv models.csv` 清点，再在 AD 核实模型、定位、板面和干涉。未完成的封装列为待补，不能按已建模交付。

## 新板默认动作

脚本路径相对本 Skill 根目录。定位本文件后用脚本绝对路径，项目请使用用户工作区中的绝对路径。核心工具用 Python 3.9+ 标准库，Windows 可用 `py -3 -X utf8`。直接读 AD 二进制和同步库需 olefile 0.47，STEP 实测需 CadQuery/OCP，缺依赖时继续做其余检查。没有 Python 时按 [项目模板](assets/project/) 完成能做的工作，并记录未执行的检查。

先根据设计实际内容组合模块。默认检查 base，有电源转换或需审查供电路径加 power，主控与时钟加 mcu，USB/Type-C 加 usb，I²C、SPI、485 加 bus，模拟采样加 analog，RF/天线/模组或无线链路加 rf，干扰和抗扰加 emc，快边沿和差分链路加 highspeed，隔离和安规加 safety。一次选择多个，避免遗漏次要功能。只处理某一问题时直接读相应指南。

1. 新板运行 `python scripts/new_project.py "<全新项目目录>" --rev A --variant Base --topics power,mcu,usb,rf`，替换板号、修订、变体和实际模块。A 和 Base 仅是工作目录默认名。已有项目只补当前需要的表，不重新初始化。不要把用户项目放进 Skill 目录。
2. 填写生成的 `START.md` 与 `Review/` 下相关表。先列系统框图、供电与接口，给出器件候选和选择理由，再列图页、关键网、端点及默认状态。做至少一个可核算的关键预算，例如电源峰值和热耗散。资料欠缺则给公式、已知量与待定范围。首轮不能只交空表或待办清单。
3. 选出风险最高的电路先完成一个可审查的单元。写出每根关键网从哪个器件哪一脚到哪一脚、外围值及计算依据、保护和上电状态、布局约束与测试方法。未核实脚号用功能名和“待核”，暂缓对应定版。具体器件确定后补全所有脚。
4. 优先验证板框和连接器、最难封装的扇出、关键回路和高度。列出层叠候选、规则作用域、走线顺序、参考面和回流。[默认规则](references/defaults.md)用于试布，落实工艺依据后再定版。区分 Constraint Manager 与旧 Rules 入口，不自行迁移。
5. 改板先做变更影响清单，再检查库链接、ECO、规则、已布网络、3D 和所有受影响变体。避免无关重编号、批量换库或覆盖旧输出。

## 设计前和改完后用同一份判据

新板的 `Review/<修订>/<变体>/checks.csv` 由 [117 条检查项](assets/knowledge/checks.csv) 组合而成。已有项目用 `python scripts/plan_review.py --topics mcu,bus,analog` 查阅，加 `--out "<新表.csv>"` 另存。按实际范围替换模块。Guide 列指向 references 下同名 .md。设计前定 Target 和 SourceAndRevision，设计后填 Observed、Evidence、Status 和 Retest。通过需留依据，不适用需写理由，缺证据标待验证。不要根据新导出的结果改写原先预期。

**原理图任务**先看用电设备和接收端要求，再从源头检查每段。完成以下动作。

- 用 `states.csv` 复核未上电、局部上电、复位、固件接管、正常和故障。对每条危险控制线说明默认状态由谁保证。检查参考图与手册保证值冲突、跨页作用域及多单元符号。
- 按任务执行 `check_circuit.py` 的 logic、i2c 或 adc 模型，预算填 `budget.csv`。交付一份可在 SchDoc 落图的网络端点和外围值表，标注供应条件、关键假设与布局约束。
- 校验独立意图表与工程网表，运行 `python scripts/check_nets.py expected.csv actual.net`。分别核对原理图、PCB 分网和实际铜连接。ERC 无报错也要查电气边界，同网同名也要查物理断点。单做图面整理时验证网络、端点和 UID 保持不变。

**布局任务**从结构基准和真实引脚出发。先标出固定位置、上下禁区、天线窗口、隔离、热源和通道，再摆器件。

- 给出顶底面方向和基准。在 `Review/layout.csv` 记录每组的锚点、近邻、避让、回流和热路径。比较芯片允许朝向，按焊盘方向摆去耦与保护，先试最难扇出和最窄通道。缺尺寸时交相对摆放草图，注明待定尺寸。
- 由独立结构要求与 PCB 实测点运行 `python scripts/check_placement.py constraints.csv actual.csv`。检查原点、板面、角度和同面焊盘中心距。再在 AD 逐层核对实际铜、参考面、插拔、工具与探针空间。更改位置后重跑受影响的检查并更新贴片图。

**每次布线或改线**执行 ROUTE01–11、STD01–02 和相关铺铜检查。以[布线规范](references/routing.md)为默认，设计前落实到作用域，布线后按相同目标验收。

- 在间距、回流、阻抗、时序、安规与必要分支均满足时，选最短可行路径。优先直连和 45° 转向，减少多余折角、凹折、碎线和换层。优先调整可移动件和出线方向，保留必要的等长与避障。
- 普通矩形芯片焊盘用 CHIP，沿中心轴等宽直出，盘外至少 0.20 mm，优先 0.30 mm 再转弯、换层或变宽。电源及大电流优先等宽引出后平滑展宽。其他信号和有依据的特殊扇出按适用规则。同排同类脚尽量对齐。实测首宽、中心偏移和盘外直段。特殊扇出按厂家要求记录例外。
- 普通机械通孔默认采用 **0.30 / 0.50 mm**（AD 孔径 / 焊盘外径），两项都是设计下限。优先选板厂常规无附加费工艺，板厂要求更大时从严。 孔径增大时同步加大外径，单边名义孔环至少 0.10 mm。小于下限先调整布局和扇出，列出例外与报价影响，禁止自动缩孔。
- **同域地孔适当加密**。优先补快边沿换层、去耦返回、接口、屏蔽边界和宽地铜重合空档。普通边界先试 3 mm 中心距，必要处可试 2 mm。控制板边、孔距和铜颈，禁入天线净空、安规隔离和结构区。射频围栏另按频段和实际结构确定。按[铺铜复查](references/fabrication.md)检查重铺后逐孔实铜、最大空档和成本。
- **大电流电源换层优先用并联过孔。** 从电源到负载并沿回流逐段核实，优先同层短宽直连。必须换层时，空间和净距允许就近布置双孔或多孔，去程和回程都要检查。两端宽铜同时接入，避免排孔切窄铜带。保留单孔时记录原因和复核依据。
- 按电流、层跨、最小孔铜、压降和温升[比较并孔与增径](references/power-vias.md)。用 `via_calc.py` 初估直流损耗，不得按固定安培数配孔。重铺后逐孔核两端实铜、孔环、回流与盘中孔工艺。
- 有起点、目标和有序线段时运行 `python scripts/check_routing.py pads.csv tracks.csv`。仅凭截图先指出位置和取证方法。最后逐层整理线组与孔列，核实原搭接、重铺、实际铜连通性及 DRC。

**每次布局、改针或发布**执行 SILK01–04。测试点、指定调试过孔和通孔信号排针须在实际使用面逐点逐针标功能。标清首针、行序、板端 TX/RX、供电电压和地。普通换层孔无需逐孔加字。用 `python scripts/check_silkscreen.py expected.csv actual.csv` 比对独立针表和实查表。核最终丝印 CAM、阻焊与装后可读性。缺字、错面、被遮挡或只有位号时单列，不按已标处理。

顶针按[针头与套筒](references/silkscreen.md)分开核对。沿用夹具针距。没有指定时可从 2.54 mm 中心距和 Ø1.60 mm 圆形裸铜接触区试布，放大焊盘后复查开窗、禁锡膏、偏心、相邻器件及压测方向。

**专项和工艺任务**按[EMC、高速、模拟和安规](references/specialties.md)分别落实。用 `check_fabrication.py` 检查独立限值与测量，比较同口径成本。安规间距、差分时序、铜皮连接和抗扰均需独立证据。

**电源任务**按实际型号、封装和工作模式对照原厂布局。以逐引脚连接、局部摆放和复测条件一并交付。

- 在 `power/loops.csv` 比较切换前后路径。常规 Buck 先看输入端换流，Boost 先看输出端，四开关两边都看。控制 SW 铜区，单独追踪自举、驱动返回、FB、感测正负端和地汇接。LDO 核压差、输入输出电容、反灌与散热。
- 单个直流串联路径用 `python scripts/check_power_path.py path.csv --current-a <安培> --copper-c <铜温> --budget-mv <往返预算>`。逐段核去程、回程和接触电阻。分支与平面需另算。热稳态、启动、模式切换、纹波和负载阶跃分别验证。

**射频任务**先辨认主板是否真的有射频馈线，按完整型号选择天线分支，再开展计算。

- 对紧凑单端馈线，原厂允许时匹配 R/L/C 默认先选英制 0402（1005 公制），优先最短可行主路和最少必要器件。并联件信号焊盘直接落在主路，避免十字、T 形支线和空贴残桩。单层直线段用 [中心线检查](references/rf.md) 的 `check_feed.py` 复核，另查地回路和全带性能。
- 明确裸芯片匹配、均匀受控段、天线调谐及各自参考面。在板框和层叠冻结前给每层及外壳禁入边界，列出馈点、地和例外。用 `check_keepout.py` 预筛有依据的包络，再对照实际 CAM/STEP。
- 仅对适用结构用 `rf_calc.py line` 初算，AD 按实际叠层和阻焊建阻抗配置并核实 W/S。拿到复阻抗或已校准馈点 .s1p 后用 `rf_calc.py match` 比较直连和候选，用 `check_s11.py` 核对带边、步进和最差点。未给频段、参考面或层叠时，先交约束和待测清单，不提供虚构成品线宽和匹配料值。
- 给出裸板与最终电池、外壳、线束状态的复测方案。阻抗条、端口回损、效率、链路和合规分别下结论。

## 核对与放行

- 元件逐脚核对用 `python scripts/check_pins.py "<单料号四表目录>"`。核对表来自四个独立来源，另验实际网络、极性、几何与机械配合。
- 贴片图默认用用户的 **InteractiveHtmlBomForAD**。先辨认发布版与分支。新板在插件中明确选择 Mechanical 1，逐个核外形、缺口、内孔和圆弧。优先按板号、修订和变体逐位号对照。插件过滤、板框来源、分组、底面和坐标语义见插件实操。不要假定它识别 AD 的 Not Fitted 或会按 MPN 拆行。
- 有 HTML 时运行 `python scripts/check_assembly.py --html "<贴片图>" --list`。有独立基准时加上 `assembly.csv` 位置参数及可用的 `--bom`、`--pnp`。按位号解释差异，修正源数据后重新导出。HTML 自查通过仍需核物料与实际方向。
- 工程验证、ECO、批量 DRC、3D、CAM 及装配检查逐项记录。用 [复核记录](assets/project/review.md) 区分裸板、装配和首板测试结论。涉及错误接线、未知安全间距、漏网、干涉、不可制造或错料错装时，标出受影响范围与阻塞项。没有证据就标待验证。
- 正式输出后按[交付核验](references/release-check.md)运行 `release_check.py --quiet`，核清单、修订、时间、摘要、逐位号装配和未关闭项。
- 每次交付先写完成了什么、文件在哪里，再列关键假设、实测或计算结果、未验证事项和下一步。审查任务按后果排序，定位到文件、图页、位号或网络，给证据、改法及复测方法。未经要求不替用户下单或向外发送设计资料。

外部做法、适用范围与引入依据见 [整合说明](references/sources.md)。
