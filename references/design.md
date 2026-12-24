# 从原理图到投板

按任务进入相应阶段。每条关键决策保留对象、目标和单位、依据与版本、在 AD 中的实现、验证结果。缺资料时先给候选方案与受影响范围，留空待定数值，继续做无依赖的部分。下列英文菜单按当前帮助文档书写，仅在确需原生操作时激活对应项目和编辑器。

优先[静默取数](quiet.md)，按[普通板起始规则](defaults.md)试布。受控板按[专项](specialties.md)及[铺铜和工艺](fabrication.md)复核，输出后按[交付清单](release-check.md)核对。

## 1　冻结设计输入，建立预算

1. 记录板号、硬件修订、目标变体、装配数量和使用环境。用一张框图标出能量流、信号方向、电压域、隔离边界与外部接口。接口表写到连接器针号、配对端视角、逻辑电平、速率、线缆、热插拔条件和保护策略。
2. 把板框尺寸、坐标基准、孔槽、连接器插拔方向、上下限高、外壳版本和禁布区与机械图对齐。向板厂和贴片厂分别取得工艺能力、推荐叠层、阻抗服务、拼板边界、基准点和测试治具条件。区分常规工艺与需加价的极限值。
3. **逐级算电源树。** 每轨列输入范围、输出容差、启动时序、常态与峰值负载、峰值持续时间、效率及温升。按同时工作的最坏组合向上游累加，避免子轨重复计入。稳态开关电源用 `Iin ≈ Vout × Iout / (Vin × η)` 初估。例如假设 5 V 输入、3.3 V / 0.6 A 输出、效率 85%，输入约 0.47 A。另算低压端、启动浪涌、线损、限流与热降额。LDO 先核压差，再按 `(Vin − Vout) × Iout + Vin × Iq` 估算耗散功率，结合实际铺铜与环境验证结温。
4. 涉及市电、隔离、高能电池或人身接触时，记录适用标准、工作与冲击电压、污染等级、材料组、海拔及绝缘类别。分别确定电气间隙和爬电距离，复核开槽、紧固件与装配后的最短路径。依据未定时保留隔离区，禁止用板厂最小线距签核安全间距。

## 2　画出可验证的原理图

- 新建 PCB Project，保存 `.PrjPcb`，在项目下添加 `.SchDoc`、`.PcbDoc` 并纳入版本控制。按电源、控制、接口、模拟、调试等功能分图。层次设计逐一配对 Sheet Entry 与 Port，查 Project Options 中的 Net Identifier Scope。跨页高亮电源与复位网，防止同名电源意外连通、局部标签断网。
- 按数据手册逐脚核对供电与裸露焊盘、去耦、复位、启动绑带、上拉电压域、未用脚处理、晶振负载、接口保护和掉电反灌。把关键器件放置要求写到对应电路旁。对开漏总线同时按允许灌电流求上拉电阻下限，按总线电容与上升时间求上限。无交集时改拓扑或速率。
- 在 `Tools → Annotation → Annotate Schematics` 预览位号变化，保留已发布位号。多通道项目用展开后的物理位号对账。用 `Project → Project Options` 检查 Error Reporting 和 Connection Matrix，执行 `Project → Validate PCB Project`。逐条处理 Messages 的短路风险、单引脚网、悬空输入、驱动冲突和重复位号。只对已解释的具体引脚和检查项放置 No ERC，保留原因。存验证记录和原理图 PDF。
- 用 `Project → Variants` 定义 Fitted、Not Fitted、参数变化与 Alternate Part，逐变体验证跳线互斥、默认状态、供电和替代料兼容性。Not Fitted 仍可保留 PCB 焊盘。异名替代封装可能在板上形成两个同位号实例，要用变体、封装和位置区分，复查钢网与贴片数据。

**示例审查**　若 R10 把启动脚拉到 3V3，R11 把同一引脚拉到 GND，设计意图为二选一，则生产版和调试版须分别写明这两颗的装配状态、复位采样电平和阻值依据。检查芯片内部上下拉、下载器驱动和跨域漏电。两颗均不装可能浮空，两颗均装可能构成分压，常规连通检查仍可通过。把这种风险写进变体检查和首板测项。

## 3　选对约束入口，检查同步

| 当前项目可见入口 | 执行动作 |
|---|---|
| 原理图或 PCB 的 `Design → Constraint Manager` | 在 Clearances、Physical、Electrical 视图维护约束。检查类成员、差分对及原理图指令是否已导入。PCB 端 All Rules 可查高级规则，其优先级高于基础规则。若显示 View Only，记录待改项和授权依赖。 |
| PCB 的 `Design → Rules` | 用 PCB Rules and Constraints Editor 设作用域、约束及优先级，检查原理图指令和类生成设置。以 `All` 兜底，专用规则优先。例如对已有电源类设 Width 查询 `InNetClass('PWR_MAIN')`，逐一核对命中的实际网络。 |

新项目按团队兼容性选 Constraint Management。旧流程迁移为单向操作，保留原工程，需迁移时在副本比较完整规则、类、ECO 与 DRC。两个入口不并行维护。

在 Constraint Manager 中先保存再刷新。原理图端用 `File → Save` 并纳入生成的 `Constraints.xml`，PCB 端用 `File → Save to PCB`，再保存板文件。指定各类约束的维护端，避免双边覆盖。原理图执行 `Design → Update PCB Document …`，核对目标板、增删元件、换封装、网络、类和规则，先 Validate Changes，再 Execute Changes，查 Done 列并保存变更报告。意外大批删增时停下检查 Component Links 和 UID。重新比较至无未解释差异。

## 4　板框、叠层和规则

先按[机械层表](layers.md)核板级单层及封装层对。板和库分别清点，按[阻容感来源表](rlc.md)核标准模型。完成顶底翻面试验后再批量放置。

按[机械层 1 约定](mechanical.md)将新板的成品外形及贯穿挖孔绘于 Mechanical 1。对应建立 Board Shape 和 Board Cutout，分别定义钻孔、焊盘槽和 Keepout。改板后同步轮廓，复测尺寸、原点、铣刀内角和铜到边距离。逐项填写 [outline.csv](../assets/project/outline.csv)。

先按布线密度、边沿速度、回流连续性、供电和成本选层数。双层方案先试布最拥挤区域，检查地铜是否被割断。四层候选可用信号与电源走线／地／地／信号与电源走线，前提是外层能满足供电、散热和逃线需求。若采用分割电源层，逐条检查相邻信号层的参考路径。

在 `Design → Layer Stack Manager` 输入板厂确认的材料、介质厚度、铜厚和层序。在 Via Types 定义允许跨层组合，在布线规则中设孔径和外径。受控阻抗在 Impedance 建立目标、容差、参考层和可用层，绑定线宽或差分规则并交板厂复核。改叠层后刷新约束，重查 Min、Preferred、Max 及线对间距，避免仅推荐值更新。

| 对象 | 规则与验证方法 |
|---|---|
| 全板 | 按工艺设线宽、铜间距、孔距、环宽、阻焊桥、丝印避让、板边和器件间距。检查过孔、焊盘、覆铜参与的对象组合。 |
| 大电流路径 | 依据电流、铜厚、压降、允许温升和散热条件计算截面。逐段检查连接器、保险件、颈缩、热焊盘辐条、过孔阵列及回路。 |
| 高速接口 | 按接口与芯片要求设拓扑、单端或差分阻抗、偏斜和延时预算。跨串阻路径可用 xSignals 指定收发端，计入换层及已知封装延时。 |

每类各选一个应命中和一个应排除的对象验证。可右键查看 Applicable Unary Rules 或 Applicable Binary Rules。逐段试走关键网络，确认线宽、间距与过孔选择。

## 5　布局、布线与可测性

用[整板布局](placement.md)安排分区、朝向和最难路径试布，用[坐标预筛](placement-check.md)复核固定件与焊盘对。对每个变换器分别画[局部换流和采样](power-layout.md)，再算[直流供电往返压降](power-path.md)。

1. 先定位并锁定机械接口、基准点和安装孔。按回路摆器件。开关电源对照参考布局缩小高频换流环，限制开关节点铜面积，反馈从规定采样点引出并远离噪声。去耦检查电源脚到电容再回地的整条路径。ESD 器件贴近入口，避免放电路径经过敏感区。
2. 先规划回流、供电通道、散热及逃线，再布关键时序、敏感模拟和普通信号。信号避免跨参考面分割或孔洞。换层检查回流，同地参考可就近加回流过孔，跨电源域需单独设计。差分对检查极性、两路过孔和未耦合段长度。按预算调长，避免过密蛇形造成自耦。
3. 按[3D 清单](models.md)逐封装核模型和最大高度。为电源、地、烧录、复位、关键总线与故障定位安排探点。记录网络、面别、位置、预期读数及探针可达性，按治具要求复核间距与压板空间。给首板列出断电阻抗、限流上电、各轨时序、时钟复位、下载、通信和满载温升的测试顺序与停止条件。
4. 按[中心直出与最短路径](routing.md)核对 ROUTE01–11，沿每个功率换层点[比较并孔及增径](power-vias.md)。对每个测试点、调试孔和排针触点[逐针核功能丝印](silkscreen.md)，用实际操作面与最终生产资料复核。

## 6　验证和发布

1. 核对覆铜网络、优先级和搁置状态，恢复应参与生产的铜区，执行 `Tools → Polygon Pours → Repour All`。查孤岛、细颈、回流和热连接。复查拼板分板应力、贴装方向、工具空间、支撑与返修可达性。
2. 在 `Tools → Design Rule Check` 核对 Rules to Check 的 Batch 列，启用报告后执行 Run Design Rule Check。确保未触发提前停止，并检查未布线、短路、间距、线宽、孔、板边、阻焊、丝印、器件碰撞及相关时序规则。保存规则范围、完整报告与例外依据。在线无标记不能证明批量检查完成。
3. 用 `File → New → Output Job File` 配置裸板、装配与验证输出。复核每项 Data Source、变体和目标目录，逐个 Output Container 执行 Generate content。若制造输出的变体标红，可能退回基准设计，先解决再出图。按厂约定给出 Gerber X2 与 NC Drill 或 ODB++ 等接收格式，附层叠、板图、孔槽和阻抗说明。分变体输出 BOM、坐标、装配图、钢网数据与测试资料，另核交互贴片图。
4. 用 CAMtastic 或独立查看器重新导入实际发包数据，核对层序、极性、单位、原点、板框开槽、金属化与非金属化孔、阻焊和钢网叠合。条件允许时提取网络，与设计导出的 IPC-D-356 网表比较。保留截图、核对结果、文件清单和修订标识。关键差异或未完成验证需列为阻塞，改板后重跑受影响检查并重新导出。

每项未关闭问题写明位号或网络、触发条件、后果、建议改法和复测方法。批准的例外需附责任人、适用修订和证据。工厂提出改孔、移丝印、改阻抗线宽或更换物料时，逐项回写设计源并核对差异，避免下次改版丢失。

## Altium 官方操作参考

- [原理图验证](https://www.altium.com/documentation/altium-designer/schematic/design-validation) · [装配变体](https://www.altium.com/documentation/altium-designer/design-variants) · [ECO 与同步](https://www.altium.com/documentation/altium-designer/sch-pcb/keeping-synchronized)
- [Constraint Manager](https://www.altium.com/documentation/altium-designer/sch-pcb/constraint-manager) · [传统规则与作用域](https://www.altium.com/documentation/altium-designer/pcb/defining-scoping-managing-design-rules) · [层叠及阻抗](https://www.altium.com/documentation/altium-designer/pcb/defining-layer-stack)
- [批量 DRC](https://www.altium.com/documentation/altium-designer/pcb/drc/setting-up-running) · [OutJob](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs) · [CAM 验证](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/cam)
