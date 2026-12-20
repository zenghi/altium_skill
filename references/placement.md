# PCB 元件布局与试布验证

用户说“帮我布局”时，先交一版能在 AD 中复现的摆放方案。给出带方向和尺寸的顶底视图、固定件坐标、关键芯片朝向、每组外围对应的引脚、预留通道及最难布的局部试验。已有工程先保存布局基线，按[改版复核](ad-review.md)保护已确认的位置和走线。缺板框或封装时先给相对位置、所需空间和失效条件，实际坐标标待核。

用[布局表](../assets/project/layout.csv)记录每组元件的定位基准、板面、朝向、近邻、禁区、通道、返回路径、热流和可达性。锁定时写理由。试布完成后填实际结果、证据和状态。可参考[采集板的分组样例](../assets/placement/example/layout.csv)。

## 1. 在板框上确定不可移动的对象

1. 对齐机械图、板框、孔槽、禁区、拼板边和外壳 STEP。统一单位、板顶视原点、+X/+Y、Z 基准和正转方向。底视图标出观察方向。抽测两处相距较远的基准和一个非对称特征，排查缩放、平移和镜像。
2. 先摆安装孔、定位销、连接器、开关、指示灯、显示屏、传感器、天线及有固定位置的测试触点。按 **插合面、发光中心或感测点** 定位，再换算为封装原点。顶面刚体可用 `封装原点 = 目标功能点 − 旋转后的局部偏移`。翻面先按实际 AD 封装变换验证镜像。
3. 连接器逐项核对开口、1 脚、接触面、卡扣和插拔行程。叠板加上对插板厚、插入深度、紧固件、连接线和工具轨迹。壳体可按图探出板边，支承焊盘与定位柱须落在设计要求的基材或孔槽上。用实际凹口和铣边检查，避免只看板框外接矩形。位置确认后锁定并另存坐标快照。
4. 顶底分开估算可用面积。板面减去不可放置区域的**并集**，避免重复扣除。再求该面器件 Courtyard 面积之和与可用面积的比值。固定件要么计入分子，要么先扣除其占位。这个比值只比较同一口径的候选，另画最窄通道、孔阵列、隔离区、散热区和双面支撑点。

## 2. 先看电流和信号，再摆器件

在图上画出主电流的去向和回路、外部放电路径、快速数字信号及其参考层、微弱模拟信号和主要热流。把元件按真实连接分组。每组标出“谁必须靠近哪个焊盘、谁要避开哪个区域、依据是什么”。分别注明焊盘中心距、铜边距、壳体间距或允许走线长度，量法不可互换。

| 优先确定 | 怎么摆 | 从相反方向验证 |
|---|---|---|
| 外部接口与保护 | 入口先留 TVS、滤波和接地路径。保护线从连接器直接经过对应 TVS 焊盘再去受保护侧，避免长支路和保护前换层。壳地与电路地连接按系统设计。 | 从接收器沿信号倒查至入口。确认未保护段没有贴着复位、ADC 或内部信号返回，放电电流有低电感出口。 |
| 电源、发热与隔离 | 按[电源布局](power-layout.md)整体预留功率回路、反馈、散热铜与过孔。用各工况损耗找热源，给热扩散、风道、散热器和压接件留空间。隔离边界贯穿各层及紧固件。 | 从最大负载查回供电端和回流瓶颈。从温度传感器、晶体、电池和基准源查邻近热源、背面器件和共用铜的导热。 |
| 主控与高速数字 | 让 USB、存储器、时钟等引脚朝向对端。按实际拓扑给源端串阻、接收端终端或分支留位，DDR 等按控制器与存储器参考设计摆放。保留调长空间及连续参考面。 | 从接收端按实际焊盘顺序回看驱动端，检查交叉、极性、层变换和回流过孔位置。核时序预算时计入封装和过孔。 |
| 模拟、传感器与 ADC | 从接口、保护、前端放大、抗混叠到采样端顺排。把高阻输入、运放反馈和采样电容节点做短。VREF 储能、模拟供电滤波及返回就近布置。分区后按器件资料决定地连接，避免高速线跨地缝。 | 从 ADC 输入、VREF 和模拟返回脚反查，检查时钟、PWM、开关节点、显示排线或负载回流是否经过其下方及邻层。 |
| 射频与天线 | 板框阶段先落实[分层和三维净空](antenna.md)，再留匹配器件和受控馈线通道。与电池、金属、时钟、磁件和装机线束一起摆。 | 从天线馈点回看参考地何处开始、何处终止。核对底件、内层铜和机壳，区分自带天线模组与主板射频馈线。 |

上述优先级服从具体约束。例如天线窗口或板对板连接器决定外形时应先处理。普通上拉、配置电阻、状态灯等在关键器件和通道确定后补齐。不要让整齐排列迫使关键路径绕行。

## 3. 芯片旋转和局部摆放

从封装顶视图、实测库焊盘坐标和网表建立**引脚组 → 对端 → 所在方向**表。BGA 以球位和可逃线层判断，QFN / QFP 逐边核实引脚数量和顺序。对允许的角度用同一板框、规则和叠层比较，先排除机械冲突、供电无出口、必经隔离区或时序明显不可达的方案，再比较交叉、换层、局部拥堵和返修空间。飞线短只能帮助初选。若需要换 GPIO，先核对复用、上电状态、电压域、调试和固件分配，再回到原理图做 ECO。

为**每颗去耦电容**记录所服务的电源脚、回流脚或接地 EP、回流过孔和参考层。按手册的电容组合和优先级摆放，旋转电容让对应焊盘朝向引脚和近端地孔。沿 `电容电源端 → IC 电源脚 → IC 地脚或接地 EP → 地铜与过孔 → 电容地端` 描出高频闭环。反查每个供电脚是否有对应路径。靠得近但共用细长回线、跨槽或绕过孔阵列时仍需调整。比较同面与背面方案时计入垂直路径、过孔对间距、扇出和背面装配条件。

同时摆**晶体、串联件及负载电容**，按手册核对回地、寄生、屏蔽和禁布。以 ESP32-S3 裸芯片为例，乐鑫 Crystal 一节要求保留完整参考地，晶体与时钟引脚的间隙至少 2.0 mm，输入输出线不打孔，串联件靠芯片。这个间隙不能直接转换为任意 MCU 的焊盘中心距。高速数字线、磁件和热源避开该区域。

## 4. 在 AD 26 操作

1. 核原理图与 PCB 的 ECO、网络、封装和位号。用 `Tools → Cross Select Mode` 在原理图按功能顺序选件，在 PCB 运行 `Tools → Component Placement → Reposition Selected Components` 依次放置。先做一组验证对应顺序。
2. 移动时用空格和 Shift+空格按配置步进旋转，`L` 翻到另一面。X/Y 会在同面镜像。用 `R` 切换摆放避障模式，看状态栏。Push 可能移动邻件。需要精确定位时在 Properties 中核对 Location、Rotation、Layer 与整件锁定状态，区分锁定位置和锁定内部图元。
3. Properties 的 X/Y 对应库参考点。`Tools → Component Placement → Place From File` 则依赖已有同位号元件及贴片文件的 Center-X/Y（Mid-X/Y）、Comment、Designator、Layer、Rotation 和单位，忽略其他坐标列。先在副本试一个偏心件和一个底面件。勿把库原点审查表直接当作该导入文件。见[原点与吸取点](library.md)。
4. 沿用工程中的 Constraint Manager 或 Rules。核实 Room Definition 的目标与内外条件，按区域检查 Height、Permitted Layers、Component Clearance。确认间距检查采用元件边界还是真实 3D 模型，后者还依赖模型完整性。该间距规则不检查模型与板面本身的干涉，沉板件、壳体和活动区另做 STEP 合装。

## 5. 正式布线前先试最难的位置

- 保存试布前版本。先在副本选密脚连接器或 BGA 的电源、地和最内排信号，再试最紧张的差分通道、晶体、采样及去耦回路。对未布线的表贴器件可用 `Route → Fanout → Component`，确认孔型、允许层和 Fanout Control，核对未逃出焊盘。若临时搁置铺铜，记下并恢复原状态。自动扇出跨 Room 后复核线宽。
- 用 `Route → Interactive Routing` 或 `Interactive Differential Pair Routing` 按真实规则试走。每条关键路径列出入口、出口、最窄处、过孔及参考层。重铺后把信号与返回路径叠看，检查焊盘避空和密集反焊盘是否切断参考面。电源与地的每个焊盘要有可制造的出路。盘中孔、盲埋孔或更细工艺须另核工厂能力和成本。
- 失败时先定位阻塞物，再尝试旋转外围、移动对端、改变分区或调整叠层。逐次比较同一组测试。普通交互布线过程中 `Backspace` 可撤回最近一次提交，结束后用基线副本恢复最稳妥。沿用试布成果时逐段确认保留的走线与过孔，清除试验残段，复查锁定件、原有网络、覆铜和 DRC。不要对已布工程整板撤线。

### 例子 · 带 USB、SPI 存储和模拟输入的虚构采集板

假设板框 70 × 45 mm，顶视左下角为原点，+Y 向上。J1 的 USB 开口中心固定在 (35, 45)，若旋转后从库原点到开口中心的偏移是 (0, 3)，J1 的原点目标应为 (35, 42)。J2 模拟接口在左边。主控 U1 库原点暂放 (35, 22)，SPI 存储 U2 在下方，晶体 Y1 在右方。以下只比较引脚方向，暂未核对真实封装。

| U1 顶面逆时针旋转 | USB 引脚 | SPI 引脚 | 晶体引脚 | ADC 引脚 |
|---|---|---|---|---|
| 0° | 左 | 右 | 上 | 下 |
| 90° | 下 | 上 | 左 | 右 |
| 180° | 右 | 左 | 下 | 上 |
| 270° | 上 | 下 | 右 | 左 |

![70 × 45 mm 采集板，比较引脚朝向并估算 SPI 通道](../assets/placement/example/floorplan.svg)

先试 270°。J1 至 U1 沿上方通道布保护与差分线，J2 到 ADC 留在左侧，右侧晶体下方保持完整参考面。若 SPI 四根普通单端线须在同层平行通过，假设线宽 0.10 mm、线间隙 0.10 mm、两侧各需 0.15 mm，则障碍物铜边之间至少要 `4×0.10 + 3×0.10 + 2×0.15 = 1.00 mm`。若量得 0.86 mm，缺 0.14 mm。先移开占道测试焊盘并复核探针空间，再重试弯折与扇出。此估算只检查直线段宽度，未计过孔及额外串扰约束。

## 6. 反查装配与可测性

| 从哪里查起 | 通过前要看到的证据 |
|---|---|
| 顶面、底面与剖面 | 轴向插拔、螺钉工具、连接器背脚、背面器件、线束和上下限高都留出公差。跨面后复核焊盘、层对、丝印、极性与 3D。 |
| 拼板与组装 | 基准点、工艺边、夹具及顶针不冲突。检查分板应力对 MLCC 的影响、重件二次回流、贴装吸嘴、AOI 遮挡与返修空间。按实际贴片厂要求调整。 |
| 测试工装 | 区分裸板 Fabrication 与装配后 Assembly。按 Testpoint Style / Usage 和 `Tools → Testpoint Manager` 核覆盖率，再模拟探针及其支撑。核电源、邻近地、复位、烧录、故障及启动脚。敏感高速线避免额外探测支路。 |
| 最终设计数据 | 逐变体对照顶底交互贴片图、BOM 和贴片坐标。用[布局预筛](placement-check.md)复核固定件和同面焊盘间距，用[净空预筛](keepout.md)查已登记的包络。重新打开 PCB 检查最后位置，保存关键回路、试布、合装及未解决项。 |

## 参考资料

- Altium [元件属性](https://www.altium.com/documentation/altium-designer/pcb/placing-components) · [旋转与翻面](https://www.altium.com/documentation/altium-designer/pcb/placing-components/simple) · [分组及坐标放置](https://www.altium.com/documentation/altium-designer/pcb/placing-components/advanced-tools) · [放置规则](https://www.altium.com/documentation/altium-designer/pcb/design-rule-types/placement) · [交互布线和扇出](https://www.altium.com/documentation/altium-designer/pcb/routing/interactive) · [测试点](https://www.altium.com/documentation/altium-designer/pcb/adding-testpoints)。
- TI [ESD 防护布局 SLVA680A](https://www.ti.com/lit/an/slva680a/slva680a.pdf) §2、[高速接口布局 SLLA414A](https://www.ti.com/lit/an/slla414/slla414.pdf) · 乐鑫 [ESP32-S3 PCB 指南](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#crystal-layout) · ST [AN2834 Rev 10](https://www.st.com/resource/en/application_note/an2834-how-to-get-the-best-adc-accuracy-in-stm32-microcontrollers-stmicroelectronics.pdf) §4.2.13–14。
- 参考的外部方法包括 ScottJeong 的[芯片朝向比较](https://github.com/ScottJeong/altium-claude-skills/blob/586ca3db7a9ee3dc5935c38a0a89c7704b6b6b1f/altium-pcb-placement/references/rotation-decision.md)、Keitark 的[连接器与密脚逃线](https://github.com/Keitark/pcba-design-skills/blob/d41e9996f052016727403236cf0f7476f8f23a1b/.agents/skills/pcb-layout-review/references/connector-stack-and-fanout.md) 和 studio-edul 的[分区与布局基线](https://github.com/studio-edul/pcb-layout-skill/blob/62921624db3dffdb0afa097f6b270f68acde3c4d/skills/pcb-layout-design/SKILL.md)。具体插合方向按机械图和实物决定，间距与占用按本板工艺复核。
