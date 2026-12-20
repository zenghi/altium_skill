# 从料号到可贴装的封装

新建库、导入第三方模型、换料或改封装时使用。先确定当前项目采用文件库还是 Workspace 元件，沿用项目的命名、图层和零度约定。对在用库修改时保留旧版本和受影响位号清单。

## 1. 先锁定实物

每个订购料号建立一条核对记录。保留厂商、完整 MPN（含后缀）、封装代码、数据手册版本与页码、封装图、推荐焊盘图、钢网建议、3D 来源与版本。写清图纸单位、视角及基准。区分器件俯视图、底视图、PCB 顶视焊盘图、连接器对插面视图。转换后用 1 脚、末脚和一个非对称特征验证，防止镜像。

同一商品名可能有不同脚序、裸露焊盘或高度。库名至少能区分本体、引脚数、节距和关键变型。示例 `QFN16_3x3mm_P0.50_EP1.70x1.70_A` 只演示命名。片阻注明英制或公制，避免将 0603 英制与 0603 公制混用。若只有本体图，先列缺失的焊盘设计依据，暂缓封装签核。

## 2. SchLib 符号与逐脚映射

1. 从厂商引脚表录入。多脚器件可用 `Tools → Symbol Wizard → Smart Paste`，按字符串核对 A1、01、EP 等编号。引脚电气端点朝外，放在与原理图一致的栅格上。新库可先用 100 mil，密集处用 50 mil，试接导线确认吸附。
2. `Designator` 填物理脚号，`Name` 填功能名。按真实驱动方向设置 `Electrical Type`，区分 Input、Output、I/O、Power、Passive 等。仅下拉的开漏输出可按 Open Collector 建模并复核上拉。按功能分组，标明低有效、差分正负和供电域。多单元器件检查共用电源单元已放置，每个物理电源脚可追溯，避免隐藏脚自动跨域连接。
3. 在文件库元件中添加 Footprint 模型，打开 `PCB Model → Pin Map` 检查每个候选封装。Workspace 在元件级关联符号和封装修订。默认按 Pin 与 Pad 的 Designator 对应，逐项说明非同号、一脚多焊盘、重复焊盘号、屏蔽壳和纯机械孔。NC、DNC、保留脚及裸露散热焊盘（EP）各按手册处理，禁止凭名称推断接地。
4. 按[引脚核对流程](pins.md)比对独立抄录的手册数据、符号、映射和焊盘。在测试原理图放置元件，给可独立连接的脚分配可识别网络。执行项目验证和原理图至 PCB 的 ECO，核查实际焊盘网络。逐行双向核对，既找漏脚也找多余铜焊盘。仅有引脚数相等或 ERC 通过无法发现相邻脚互换。

示例为虚构芯片的记录节选，实际项目需覆盖全部脚并附出处。

| 厂商脚号与功能 | 符号 Pin | 封装 Pad | PCB 期望 | 验证动作 |
|---|---|---|---|---|
| 1 / EN | 1 | 1 | REG_EN | 追到使能电路并对照顶视图 |
| 8 / DNC | 8 | 8 | 无网络 | 按本例手册要求检查无走线和覆铜接触 |
| 17 / EP | 17 | 17 | GND | 按本例手册要求检查地铜与散热通路 |
| 定位柱 | 无 | NPTH | 无网络 | 测孔径、孔距和铜退让 |

## 3. PcbLib 及工艺层

以顶面安装姿态建库，使用焊盘中心坐标表按基准定位。用 `Reports → Measure Distance` 复测相邻节距、首末脚跨距、两排间距、孔距和板边伸出量。等距单排有 n 个脚时，首末中心距应为 (n−1) × 节距。用 IPC 向导生成后照样复核厂商推荐图和装配厂工艺。

| 对象 | 如何定义与验收 |
|---|---|
| 贴片铜 | 在 Top Layer 设 Pad 的中心、宽长、形状、旋转和编号。复查趾端、跟部、侧边及相邻铜间距，分清本体尺寸与推荐焊盘尺寸。 |
| 通孔与槽 | 用 Multi-Layer Pad，分别设置孔形、宽长、角度、Plated 和铜环。普通方脚入圆孔按最大截面对角线、位置公差和装配余量校核最小成品孔，压接孔按厂商专用公差。NPTH 取消 Plated，检查各层铜退让。回读钻孔和铣槽输出，核对成品孔与加工要求。 |
| Solder Mask | 图形代表开窗。按厂商的阻焊定义或非阻焊定义要求配置，优先使用适用规则。用最小阻焊桥、对位公差和邻铜检查实际开窗，记录局部覆盖规则的理由。 |
| Paste Mask | 按钢网厚度、工艺与器件要求定开口。EP 需分窗时关闭该焊盘的自动整窗，再绘制分窗。用实际开口总面积除以目标焊盘面积复算覆盖率。确认散热过孔防漏锡方案，回读钢网层排查重叠整窗、漏窗和意外通孔开口。 |

例如，假设 EP 为 2 × 2 mm，钢网分成四个互不重叠的 0.8 × 0.8 mm 方窗，则名义覆盖率为 4 × 0.8² ÷ 2² = 64%。若回读时仍是一个完整方窗，先查自动开窗是否残留。此算例只演示复核方法，实际开口形状、覆盖率和窗间桥宽由器件与贴片工艺决定。

在 `View Configuration → Add Component Layer Pair` 建立顶底配对并指定 Layer Type，先检查目标板映射再翻面。按用途配层，避免只靠 Mechanical 编号。

- **Assembly / Designator** 画真实本体外形、1 脚、极性、插接方向，用动态 `.Designator` 显示实际位号。装配图和丝印分开验收。
- **Courtyard** 用闭合轮廓包住本体与焊盘并留工艺余量。给插拔、工具和活动件单独定义禁布或结构空间。检查所用间距规则是否覆盖这些区域。

另外在丝印层 **Top Overlay** 预留装后仍可见的 1 脚点、二极管阴极条或电容正极标记，检查丝印与阻焊开窗的间隔。避免重复放静态位号。对导出的 InteractiveHtmlBomForAD 页面逐面核验标记，未显示时随附带方向的装配图。

## 4. 库原点、吸取点与零度

用 `Edit → Set Reference → Location` 明确库原点。对称贴片可选本体中心，偏心件记录吸嘴可接触平面、坐标偏移及零度示意。与贴片厂约定坐标列、板原点、单位、旋转正方向、底面观察方向和是否翻转。

AD 的 Pick and Place 输出中，`Center X/Y` 来自最外侧焊盘位置的中点，`Ref X/Y` 为库原点，`Pad X/Y` 为 1 号焊盘。假设连接器顶面零度放置，Ref X 为 10 mm，最外焊盘 X 为 8 和 16 mm，则 Center X 为 12 mm。若吸取点定在库原点，误选 Center X 会偏移 2 mm。先用顶、底各一个偏心件试导，核对坐标列和极性。软件的 `Y-Flip Bottom Side Components` 文档指定的是 Ref-Y、Pad-Y，防止后处理再次翻转。

## 5. STEP 和结构验收

1. 优先使用与完整料号一致的厂商模型。文件库中用 `Place → 3D Body` 嵌入 STEP，置于 3D Body 层对的顶层。Workspace 可关联受控版本。缺少精确模型时按最大外形建简化包络，标出未知特征与未验证项。
2. 按 `3` 进入 3D，复测本体尺寸、脚距和总高以排除单位错误。调整 X/Y/Z 旋转及位置，或用 `Tools → 3D Body Placement → Orient and Position 3D Body` 按顺序匹配三对不共线基准点。检查 1 脚、最远脚、定位柱与插接口。
3. 以安装面校核 Z。Standoff Height 从板面量至模型最低处，穿板引脚可能需要负值。检查本体离板、引脚穿出、沉板深度、底面器件及最高点，记录最大公差下的剩余间隙。
4. 在测试板上将元件移到底面并旋转，复查层、模型、文字和坐标。执行适用的元件间距 DRC，另将整板 STEP 与外壳、紧固件和对插件合装检查，覆盖插拔与工具行程。保留测量值、截图及差异记录。关键接口缺图时列为待验证，模型错位或存在干涉时标为失败并修正后重测。

## 6. 改库后复验

每个变更列出受影响的元件、封装修订、位号和装配变体。先在工程副本更新一个实例，比较更新前后的焊盘网络、元件绝对位置、1 脚朝向和 STEP 对齐。尤其在修改库原点后，检查连接器与板边距离、走线端点和坐标文件是否同步。确认差异符合预期再批量应用，重新验证后生成配套装配资料和交互贴片图。

## Altium 官方操作依据

[符号与栅格](https://www.altium.com/documentation/altium-designer/components-libraries/creating-schematic-symbol) · [文件库与 Pin Map](https://www.altium.com/documentation/altium-designer/components-libraries/file-based-libraries/schematic) · [封装与原点](https://www.altium.com/documentation/altium-designer/components-libraries/creating-pcb-footprint) · [焊盘与开窗](https://www.altium.com/documentation/altium-designer/pcb/pads-vias) · [机械层对](https://www.altium.com/documentation/altium-designer/pcb/mechanical-layers) · [贴片坐标](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/assembly-data#pick_and_place_files) · [3D Body 属性](https://www.altium.com/documentation/altium-designer/pcb/3d-bodies) · [三点定位](https://www.altium.com/documentation/altium-designer/pcb/3d-bodies/additional-tools)
