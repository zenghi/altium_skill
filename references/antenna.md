# 天线布局、分层净空与整机结构

在定板框、开模、摆电池之前做第一轮评估。改版时从变更项重新检查。馈线阻抗、匹配电路和测量见[射频设计](rf.md)。下文的尺寸只对应注明的器件、图纸和参考板。

## 1. 先交一张能放进 PCB 的定位图

从完整订购型号和厂家参考设计确认天线形态、频段、工作姿态、馈点位置、地平面形状和安装环境。把天线、匹配网络、连接器、机壳和电池先摆在同一张图上。空间不足时比较移到板边、调整板框和外接天线等方案，列出受影响的结构件、射频风险和验证成本。

图上标注板号、修订、变体、单位、观察面、原点、轴向和旋转。以板顶视为统一坐标，另标 Z=0 的实际板面。至少用馈点和一个非对称特征确认局部坐标到板坐标的变换。对底面器件复查镜像后的馈点、短路点及板边方向。按厂家图分别画出下列区域，不能把它们合成一个大矩形。

| 区域 | 写清允许和禁止的对象 | 验收依据 |
|---|---|---|
| 辐射体 | 允许的天线图形、焊盘、短路过孔和引出段，明确其余铜、器件、孔的限制 | 顶底铜和每个内层分别叠图 |
| 馈线与地边界 | 标出连续参考地应保持到哪里，地从哪里退让，短路点接哪一层 | 馈点附近放大图、回流路径和网络 |
| 基板 | 区分保留介质、仅去铜、板边开缺口和封闭铣空 | 成品外形、孔槽文件及剖面 |
| 空间 | 顶底禁放区、壳体窗口、上下高度、线束活动范围，明确允许的塑料或专用材料 | 装配 STEP、最坏公差和装机实测 |

把每段边界写入净空记录。注明尺寸来自厂家规定、评估板实测、结构假设还是本机验证。缺少依据的方向保留“待确认”，不要填 0。数据齐全后按[净空预筛](keepout.md)核表。脚本的 `COPPER` 汇总多种铜对象，与 AD 的单项 `Copper` 含义不同。脚本只检查表内包络，漏列的铜层、接地弹片或线缆需要另查。

避开开关电源高 di/dt 回路、晶振、显示排线、USB 和高速时钟。多天线设备逐对标出工作频带、极化与相对方向、共用地和同时收发场景，按器件和整机隔离指标确定位置。不同频段也要验证大功率发射对弱信号接收的影响。

## 2. 按天线形态落图

### A. 模组自带 PCB 天线

先核对模组后缀及实物馈点方向。模组上已有天线和馈线，主板根据模组焊盘图供电、接地和布接口。按模组原点和朝向把天线参考投影标在[板级 M7](layers.md)，移动或翻面后更新。主板外形、结构和铺铜约束在板级落实，按要求另建分层禁布区。优先让辐射段伸出主板边缘，馈点靠近板边，保留模组其余部分的焊盘、地和散热通路。分板筋、拼板边、测试治具和连接线都要评估。

以 **ESP32-S3-WROOM-1-N8** 为例，乐鑫数据手册 v1.8 图 10-1、11-1 标出模组宽 18 mm、长 25.5 mm，天线端占 18 × 6 mm。以下三项分别核对。

1. 若在顶视图把模组左下角定为局部 (0, 0) mm，天线朝 +Y，名义天线投影为 X=0…18，Y=19.5…25.5。它只定位模组天线本身。主板板边还要校核焊盘至铣边距离、刀具圆角、贴装偏差和支承。
2. 若外形不允许天线超出整板外廓，乐鑫 ESP32-S3 硬件指南建议在天线两侧及下方切除主板材料，避免把模组放在中央并四面挖空。其**馈点在右**的示意图把左侧水平尺寸标为 Min 15 mm、右侧为 Max 2 mm、上方为 Max 1 mm。按原图核对箭头端点和最小、最大方向。这三个量描述该板边方案。切口以外的邻近主板区域保留充分地铜与接地孔。换馈点方向先查对应布局。
3. 同一指南对**装入外壳后的天线空间**建议各方向至少 15 mm。独立检查壳内上下及侧向距离，尤其是电池端盖、显示屏背板和螺柱。若未满足，记录差距并调整结构或改选天线，经整机吞吐量和距离试验再评估。

### B. PCB 走线 IFA / 蛇形倒 F 天线（MIFA）

优先拿同版厂家 Gerber 或 DXF、叠层和板框，按原单位导入参考层。用已知节距与总长校验比例，依据原图建立带网络的铜图元。逐项复核开路末端、折返间隙、馈电支路、接地短路支路、层间连接、地边界和距板边距离。不要用中心线长度相等代替轮廓相同。锁定已核实的天线几何，阻焊覆盖、泪滴、铜平衡和自动缝合孔均需单独审查。

| TI 参考设计 | 可用于复测的尺寸 | 不能漏掉的部分 |
|---|---|---|
| CC2430DB，SWRU120D，图 1-1、表 1-1 | 2.4 GHz IFA 占用约 25.7 × 7.5 mm，不含地平面。L1 为 25.58 mm，W2 为 0.46 mm。报告测试板是 1 mm FR-4。 | 馈点两边的地轮廓与短路支路。更宽主板上也要让地和元件远离辐射体末端。W2 不直接用作新板馈线宽度。 |
| CC2511 USB Dongle，AN043 SWRA117D，图 3、表 1 | 蛇形布局占用约 15.2 × 5.7 mm，W1 为 0.90 mm、W2 为 0.50 mm。 | 图中左支路经孔接地，旁边是独立馈点。保留图示第二层地边界，核对全部 L、W、D 尺寸及参考板材。 |

两例均有设计意图明确的直流通路。需要在原理图区分馈电网和 GND 时，可把受控短接做进专用 **Net Tie** 封装并对应符号，确保短接铜属于该元件。核实收发端直流偏置与隔直要求，在批量 DRC 启用 `Verify Shorting Copper`，再看 CAM 导通位置。不得全局放宽短路规则，也不要给无短路支路的单极天线补地。纯 PCB 图形核对 BOM、贴片坐标和交互图的排除结果。

### C. 陶瓷片式天线与 GNSS 贴片

先看端子图、推荐安装图和评估板的地铜范围。按实际标记定位馈电端，逐个区分地、NC、调谐端和机械焊盘。封装库记录零度、馈点标记及实物朝向，首件用贴片图与实物相互核对。

- **Johanson 2450AT18A100E-AEC**。2017-12-22 规格第 1 页定义 1 脚馈电、2 脚 NC、标记朝上。第 2 页评估板 2450AT18A100-EB1SMA 右下角 No Ground 区为 6.5 × 6.5 mm。保留安装焊盘及规定的馈入结构，2 脚不能顺手接地。该图给出评估板平面布局，未注明的内层或壳体间隙需另核。更换主板地尺寸、朝向或材质后复调。
- **Taoglas GP.1575.25.4.A.02** 用引脚与背胶安装，SPE-12-8-097-E 第 2 页的测试地平面为 50 × 50 mm，第 13 页示意上下地及馈针局部避让。对这类 GNSS 陶瓷贴片，可先按 u-blox 图 20 评估在地平面中央摆放，天空方向留无遮挡窗口，避开数字走线和金属罩。50 × 50 mm 是该组指标的测试条件，不可直接定为所有 GNSS 天线的最小板尺寸。

### D. 外接棒状、同轴或背胶 FPC 天线

分清连接器在模组上还是主板上。前者直接核对模组的配对连接器和线束，后者需设计主板射频走线及连接器过渡。按具体座子的图纸保留信号焊盘、接地脚和回流孔。乐鑫 ESP32-S3 指南的 IPEX 示例在座体下方局部各层留空，周围仍有接地焊盘和过孔，不能把该局部挖空延伸到整条馈线。

以 **ESP32-S3-WROOM-1U-N8** 为例，手册 v1.8 第 43–44 页列出第一代连接器和兼容系列，建议外接 2.4 GHz、50 Ω、最大增益不超过 2.33 dBi 的天线。该增益取自其认证测试天线。核对目标销售地区的认证条件、天线型式、线缆和料号，换型或增益变化可能需要追加测试。

在 STEP 中放入已扣合的插头、工具进出空间和线缆弯曲包络。按线束厂家规定的最小弯曲半径核实出线、卡扣、应力释放和合盖过程。FPC 按指定介质、粘贴面和走线方向定位，除非专为金属安装设计，避免直接贴在电池或金属内壁。封闭金属壳优先评估外置天线或经验证的非金属窗口，检查喷涂、金属化膜和导电泡棉。BOM 与装配图注明天线、线束和固定件，单独手装件也要有工序。

### E. NFC 线圈

按读卡面和目标卡片位置先定线圈外形、匝数、线距、跨接及回线，沿整个回路检查断路、匝间短路和意外闭合铜环。评估背后电池、屏蔽罩、螺钉和地平面造成的涡流。NXP PN7120 的 AN11564 §2.2 建议在邻近金属时将铁氧体片置于线圈和金属之间，至少覆盖线圈，外延按结构评估。带实际铁氧体、背胶和外壳测量线圈参数并调谐，再验不同卡片、角度和距离的读写。

## 3. 在 Altium Designer 26 设置边界

先按层叠表列出实际层名和类型。内层可能是正片 Signal 上的铺铜，也可能是负片 Internal Plane。按下表逐类处理。

| 目标 | AD 操作与边界 |
|---|---|
| 限制指定铜对象 | 在 PCB 或 PcbLib 用 `Place → Keepout → Solid Region` 覆盖整个禁入区。检查 `Restricted for Layer`。Keep-Out Layer 作用于所有信号层，指定 signal layer 只作用于该层。分别选择 Via、Track、Copper、SMD Pad、TH Pad。Copper 包含铺铜、Fill、Region。对象限制不能按特定位号自动豁免，也不能拦住悬伸进来的塑料或金属本体。 |
| 允许辐射铜或安装焊盘 | 按层拆分区域，绕开精确的允许图形。对天线以外的层完整设禁区。若顶层仅禁 Copper，必须另查走线、过孔和焊盘。用 PCB Filter 的 `IsKeepOut` 清点，并核实适用的 Electrical Clearance 会额外退让多少。PcbLib 内不执行板级设计规则，装到板上再验。 |
| 只挖正片铺铜 | 选中正确层，用 `Place → Polygon Pour Cutout`，重铺后量地边。该负区域影响 Polygon，独立走线、焊盘、过孔、Fill 和实铜 Region 另查。它不会铣走基板。 |
| 负片内电层去铜 | 在每个相关 Internal Plane 用 `Place → Fill` 等把目标区完整挖空。仅画封闭细线可能形成仍有铜的分割平面。复核地连续性、孤铜和残留铜岛。 |
| 元件禁放 | `Design → Rooms → Place Polygonal Room`，在现有 Constraint Manager 或 Rules 的 Placement → Room Definition 中选 Outside，并明确目标元件及允许例外。空白区创建的 Object Match 可能默认为 False。分别验证顶底对象，房间所在层不能代替查询范围。`TouchesRoom('ANT1_CLEAR')` 可筛查部分侵入，`WithinRoom` 只匹配完全进入的对象。 |
| 真实缺口与铣空 | 普通刚性板在 Board Planning Mode 用 `Design → Modify Board Shape` 处理外缘缺口。封闭内孔可在 2D 用 `Design → Board Shape → Define Board Cutout`。复查外形与加工图、内角半径和铜到板边距离。 |

以**四层板顶层印制天线**为例，假定图纸要求辐射段下各层无铜，L1 仅留天线和规定的连接，L2 负片地用 Fill 去铜，L3 正片电源铺铜用 Cutout 并限制其他铜对象，L4 限制铜并检查底件。地退让边界止于参考图指定位置，馈线下仍保留设计要求的参考面。若 L2 实际用 Signal 铺地，改用正片流程。

## 4. 验证与改版

1. 在副本里用无关走线、过孔、顶底器件各做一次**故意侵入测试**，确认预期拦截、报告或人工检查可发现，并验证合法馈点和短路点仍在。还原测试对象后核对搁置铺铜，执行 `Tools → Polygon Pours → Repour All` 和完整批量 DRC。
2. Keepout 本身不会画入 Gerber。**回读实际出厂文件**时，按正确极性查看各层剩余铜，叠加钻孔、槽、板框和尺寸基准。用厂家图或受控参考层比对辐射体、末端、短路孔和地退让，检查板厂加铜、拼板修改、板边包铜和铣边公差。保留每一层的证据。
3. 把天线**三维禁入区**与实际装配 STEP 叠合，检查最近物体和最坏偏差。假设某方向要求 15 mm、名义距离 16 mm，装配和壳件分别可能向内偏移 0.8、0.5 mm，则最坏仅 14.7 mm，缺 0.3 mm。检查伸缩、翻盖、线束移动、手握和充电状态。几何无碰撞无法证明射频性能。
4. 更换料号、旋转模组、修改板框或地铜、变更叠层、屏蔽罩、电池、外壳材料、线缆路径或选装件后，**复验板级 Room、Cutout 和三维禁入区**。对照前后版 CAM 和 STEP，列明受影响变体、差异和实测结果。报告分开说明尺寸符合性、装配符合性及装机射频性能，缺证据的项目标待验证。

## 厂家与软件依据

- 乐鑫 [ESP32-S3-WROOM-1 / 1U 数据手册](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) v1.8，表 1-1、1-2 与第 10–11 章。[模组布局及壳体建议](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#pcb-layout-design-on-a-base-board) · [IPEX 示例](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#fig-pcb-ipex-layout)。
- TI [SWRU120D](https://www.ti.com/lit/an/swru120d/swru120d.pdf) 第 1–2 页 · [AN043 SWRA117D](https://www.ti.com/lit/an/swra117d/swra117d.pdf) 第 1、4 页。
- Johanson [2450AT18A100E-AEC](https://www.johansontechnology.com/docs/1129/2450AT18A100E-AEC_tCZ7Fpd.pdf) 第 1–2 页 · Taoglas [GP.1575.25.4.A.02](https://www.taoglas.com/datasheets/GP.1575.25.4.A.02.pdf) 第 2、13 页 · u-blox [GNSS Antennas R03](https://content.u-blox.com/sites/default/files/products/documents/GNSS-Antennas_AppNote_%28UBX-15030289%29.pdf) §5.1。
- NXP [PN7120 AN11564](https://www.nxp.com/docs/en/application-note/AN11564.pdf) Rev 1.1 第 4–6 页。
- Altium [对象禁布](https://www.altium.com/documentation/altium-designer/pcb/object-specific-keepouts) · [铺铜与 Cutout](https://www.altium.com/documentation/altium-designer/pcb/signal-layer-polygons) · [负片内电层](https://www.altium.com/documentation/altium-designer/pcb/internal-power-split-planes) · [Room](https://www.altium.com/documentation/altium-designer/pcb/rooms) · [放置规则与查询](https://www.altium.com/documentation/altium-designer/pcb/design-rule-types/placement) · [板框与铣空](https://www.altium.com/documentation/altium-designer/pcb/defining-board-shape) · [Net Tie 检查](https://www.altium.com/documentation/altium-designer/pcb/drc/setting-up-running)。
