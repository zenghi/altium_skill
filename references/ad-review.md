# 改板时如何证明关键连接仍然正确

适用于接手旧工程、修改设计、核对网表和复测。具体画图、约束与发包操作见 [设计与发布](design.md)。仅做审查时保留原件，只读比较。只查一条网时，明确记录抽查范围。

## 先锁定这轮改动

1. 在 `START.md` 的决策记录写清现象、目标、依据、允许改变的对象及必须保持的行为。先写判定方法，再改板。把设计意图落实到 `Review/connections.csv` 的位号、引脚、网络、上电状态及位置要求。每个分支单列一行，包括测试点和远端采样。
2. 保存当前工作版本，保留已有未提交修改。用提交号及未提交变更快照，或逐文件 SHA-256 清单标记基线，涵盖实际引用的库、规则、结构、变体及输出配置。将本轮资料存入 `Outputs/<修订>/<变体>/Evidence/<轮次>/`，原始导出、归一表和比较结果分开。记录源板及导出范围，避免同名文件相互覆盖。
3. 先预览对象与预期差异。只改一组相关对象，保存后重开，回读实际结果。在 `Review/<修订>/<变体>/review.md` 逐项标通过、失败、待验证或不适用，附证据路径、原因和检查人。输入变更后，受影响的结论退回待验证，保留上版记录。文件存在、脚本返回成功、摘要一致都不能替代内容检查。

**分阶段判定。** 画图后凭项目验证与端点比较确认逻辑连接，ECO 后凭板端回读确认同步，布局后凭机械基准、回流路径和真实叠层确认可布性，布线后凭铜连接与批量 DRC 确认板级结果。制造文件、变体装配和实物测试分别下结论。关键差异未解决时，依赖该项的阶段保留待验证，继续独立检查。

## 分清五种连接证据

| 证据 | 取得方法 | 具体判定 |
|---|---|---|
| 预期端点 | 从电路需求、接口针表、手册与独立复核的 Pin → Pad 映射建立 `expected.csv` | 核心网络同时列必接与禁接关系。检查未用脚、裸焊盘、跳线两端和默认装配状态。 |
| 工程原理图 | 在目标工程验证后用 `Design → Netlist For Project` 选择可用格式，如 Protel。确认导出全部相关页，记录层次展开后的物理位号 | 对照设计意图，定位多接、漏接、调脚、串错电源域。缺少格式时查 Netlisters 安装情况或选可验证的导出方式。 |
| PCB 内部网表 | ECO 后用 `Design → Netlist → Edit Nets` 中的 `Export Netlist From PCB`，保留 `Exported … .Net` | 核对焊盘分网。另查 Project Options 的 Comparator 范围，在 `Project → Show Differences` 查未同步项。网名相符仍可能有飞线。 |
| 实际布铜及制造数据 | 重铺后从同一管理器用 `Create Netlist From Connected Copper` 生成 `Generated … .Net`。再按需由同版 CAM 铜层、钻孔和孔跨提取网表 | 按连通块检查同网分裂、异网合并。AD 可从所连任一焊盘取网名，保留独立块身份，禁止按名称合并。逐个核实 Net Tie、金属化、重复焊盘和窄颈。 |
| 实物测量 | 取得与版号匹配的板厂电测记录，或在断电、放电并确认测量条件安全后，按测试点矩阵复测 | 记录板序列号、装配状态、仪器、量程、测点、阈值依据与读数。装配板要考虑并联器件、保护二极管和电容充电，通断蜂鸣本身不能判定短路。 |

**双向比较。** 将独立来源分别归一成 `Net,Designator,Pin`，其中 Pin 为映射后的实际焊盘号，保留前导零。已明确且核实未连接的端点才写 `<NC>`。导出缺脚先查焊盘表和源图。重复同号电气焊盘在确认每个实体的铜连接后才归一。DNP 通常仍有裸板焊盘，禁止直接删行。遇到异名封装共用位号，要先按变体和位置消歧。

按 [端点检查说明](netcheck.md) 运行 `python scripts/check_nets.py expected.csv actual.csv`。分别核对预期与工程、工程与板、改前与改后。对每轮报告写明总端点、实际覆盖数、遗漏、额外和换网项。比较子集时保留目标网的**全部成员**以及预期端点在其他网上的记录，避免筛掉多接与换网。自动网名变化先用完整成员集合判断是否只改名，再复核依赖名称的规则与测试程序。铜连通块、特殊网桥、制造网表须另做拓扑检查，不能直接套用名称比较。

## 例子　改短供电主干，保住中途分支

假设原设计 `VDD` 连接 `U2.2、C7.1、U1.8、TP3.1`，要求只改走线。改前标出途中 T 接点、贴在线身的去耦焊盘、过孔和覆铜搭接，保存相同视角的分层图。改后按以下顺序验收。

1. 预期四个端点的分网保持不变，对比原理图与 PCB。若多出 `R4.2`，即使原四脚全匹配也要查是否意外并网。
2. 若内部网表仍为四脚，铜层出现 `{U2.2, U1.8, TP3.1}` 和孤立的 `C7.1`，按断路处理。定位旧搭接，恢复去耦支路，检查有效铜宽和回流，重铺并复跑完整批量 DRC。用同版 CAM 再查这四脚。
3. 首板另测供电端和负载端在指定负载下的压降及瞬态响应，记录测点、带宽、负载变化与阈值来源。未拿到样板时只提交测试计划。

## 从哪一步重验

| 变更 | 先回查 | 随后重做 |
|---|---|---|
| 换料、换库、调脚或改网络 | 额定参数、引脚焊盘、预期端点、ERC | ECO 与板端回读、受影响布局布线、结构、制造和所有相关变体 |
| 移件、改板框、叠层或改线 | 机械基准、参考层、受影响约束及搭接 | 连通性、批量 DRC、CAM、受影响的坐标、贴片图和首板测试 |
| 只改装配配置 | DNP、替代兼容性、启动状态和跳线组合 | BOM、钢网、坐标、装配图与交互图。若影响裸板或规则，回到工程同步 |

发现意外批量删除、规则丢失、错板或保存失败，就停止后续写入。归档现场与差异，用本轮开始前的受控副本恢复到新目录，重开核对基线端点、规则和库链接。对照用户并行改动，只重放已确认的修改。不要通过清空网络、全板拆线或覆盖用户文件来排障。

## 从 AD17 迁到 AD 26.x

- AD 26.x 动态编译，另执行项目验证。旧图隐藏电源脚可能仍自动入网，升级库时逐一核电源域。项目若仍用传统 Rules，沿用现有入口。迁至 Constraint Manager 为单向操作，先在副本对照规则、类成员和 ECO。
- 按实际 Build、扩展和脚本快照试跑小板。检查活动文档、输出路径、单位、顶底面和返回数量。AD17 参考仓库的 `OverlayInventory.pas` 只统计顶层丝印线段，且有固定盘符回退路径。勿用它证明双面丝印完整。嘉立创 EDA 的调用接口、图层编号与清线操作不移植到 AD。
- [AD 26.12.2 发布说明](https://www.altium.com/documentation/altium-designer/public-release-notes) 记录了 26.12 扩展版本错配问题。遇到 `Method not found` 先定位报错模块。属于该已知问题时按官方说明更新扩展，另行验证第三方 `.PrjScr` 的接口和生成物。

## 方法来源与核查依据

- [Daiwei191413/altium17-pcb-workflow · 1efb0cc5](https://github.com/Daiwei191413/altium17-pcb-workflow/tree/1efb0cc5ed116dc3ea36d932dd21ed0db6651416)　核查 `SKILL.md`、`assets/engineering-handoff.md`、`scripts/gate_audit.py`、`scripts/netlist_diff.py`、`scripts/OverlayInventory.pas` 和 [走线整理记录](https://github.com/Daiwei191413/altium17-pcb-workflow/blob/1efb0cc5ed116dc3ea36d932dd21ed0db6651416/references/routing-cleanup.md)。采用版本绑定、端点差异和中途搭接复检方法。
- [pyl312/pcb-knowledge-agent · 520aa888](https://github.com/pyl312/pcb-knowledge-agent/tree/520aa88857800a600cb3229bfc8223d1f6255095)　核查 `agent/eda.py`、`agent/recipes/verify_netlist.js`、`cases/case1-ldo/bom.json`、`docs/limitations.md` 和 [案例运行记录](https://github.com/pyl312/pcb-knowledge-agent/blob/520aa88857800a600cb3229bfc8223d1f6255095/cases/case1-ldo/invoke-runs/20261211-165815/run-log.md)。记录显示回读 30 脚、比对 24 脚，DRC 为零时物理叠层仍待落实。由此要求分别记录覆盖率、实测结果和未覆盖项。
- Altium 官方文档　[动态编译与旧电源脚](https://www.altium.com/documentation/altium-designer/schematic/creating-circuit-connectivity) · [项目网表](https://www.altium.com/documentation/altium-designer/design-tools-interfacing#creating_a_netlist) · [PCB 网表管理](https://www.altium.com/documentation/altium-designer/pcb/understanding-connectivity#netlist_manager) · [规则迁移](https://www.altium.com/documentation/altium-designer/sch-pcb/constraint-manager) · [脚本兼容性](https://www.altium.com/documentation/altium-designer/scripting)
