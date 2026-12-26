# 3.1 版整合说明

## AD 版本与适用范围

2026-12-24 核对 [官方下载](https://www.altium.com/products/downloads)、[发行说明](https://www.altium.com/documentation/altium-designer/public-release-notes)和[新增功能](https://www.altium.com/documentation/altium-designer/new)。目前列出的正式版为 2026-11-19 发布的 26.12.2，标准版 build 9、Develop build 8、Agile build 42。27.0 在该说明中属于后续版本。每次遇到版本差异时先核实实际版本、构建、约束系统和扩展来源，不为检查版本单独启动 AD。

- 26.12 将随附的 .NET 从 8 切换至 10，部分不兼容的第三方扩展被移除。发行说明记录扩展版本错配导致 Method not found。出现此类异常时保留日志，按正式说明核实所有扩展版本，在允许升级且已备份的测试环境按官方指引更新并重新验证。不要静默升级用户环境或将 DelphiScript、JScript 错误一概归因于 .NET。
- [原生脚本及边界](ad-bridge.md)按 [Altium 脚本说明](https://www.altium.com/documentation/altium-designer/scripting) 和公开实例整理。宿主 API、已有插件和项目输出配置需在本机小板复验。
- [离线读取](quiet.md)按实测数据结构独立实现，对照 [KiCad Altium 读取器](https://github.com/KiCad/kicad-source-mirror/blob/master/pcbnew/pcb_io/altium/altium_parser_pcb.cpp)复核部分记录语义。在 [Altium-Designer-addons 的公开样本](https://github.com/Altium-Designer-addons/scripts-libraries/tree/b491876499766563ac0cdd49b3a205e8bae3a753)上测试 5 份 PcbDoc、2 份 SchDoc 的提取与报告。样本不随包分发，不能推断最新格式全兼容。
- [缝合、网格和可制造性](fabrication.md)参考 [Via Stitching / Shielding](https://www.altium.com/documentation/altium-designer/pcb/via-stitching-via-shielding)。3 mm 和局部 2 mm 为普通板试排值，电磁、阻抗和绝缘要求需按实际条件验证。

## 可选的 MCP 工具

[eda-agent](eda-agent.md) 与 [altium-mcp](altium-mcp.md) 各自记录所核对的提交、工具签名与使用限制。工具数量和展示板来自上游演示，不能代表本机验证结果。[Skill 自更新](updates.md)只跟随 zenghi/altium_skill 的 main，不获取第三方 MCP 程序。

## 库与既有资料

当前首选源为 [zenghi/altium_lib](https://github.com/zenghi/altium_lib)。[版本清单](../assets/knowledge/altium_index.json)记录两份封装索引共同使用的源提交、各自数量和摘要。[检索与方向核查](orientation.md)优先于下文历史库记录。独立库和 IntLib 的封装按来源分别列出，完整参数与符号另查[本地增量库](library-db.md)。候选仍需逐件验收。

这套工作流为 Altium Designer 与 InteractiveHtmlBomForAD 编写。参考下列公开项目的工程方法，检查脚本、表格和示例单独实现。没有安装、执行或打包这些第三方 Skill、EDA 插件、Gerber 和仿真环境。下列历史资料核对日期为 2026-12-20。

| 参考项目与阅读位置 | 采用的做法 | 本版本中的变化 |
|---|---|---|
| [pyl312/pcb-knowledge-agent](https://github.com/pyl312/pcb-knowledge-agent/tree/520aa88857800a600cb3229bfc8223d1f6255095) 的 knowledge、agent/retrieval.py、首个 LDO 案例及 [DC-DC 回路](https://github.com/pyl312/pcb-knowledge-agent/blob/520aa88857800a600cb3229bfc8223d1f6255095/knowledge/power/power-dcdc-loop-001.md) | 设计前找适用规则，设计后用反例与同一判据复查 | [检查库](../assets/knowledge/checks.csv) 组合多个模块，按目标、证据和实测归档。保留明确待核项，不移植嘉立创 EDA 命令 |
| [Daiwei191413/altium17-pcb-workflow](https://github.com/Daiwei191413/altium17-pcb-workflow/tree/1efb0cc5ed116dc3ea36d932dd21ed0db6651416) 的 SKILL、rf-evb-review、routing-cleanup、netlist_diff | 预期端点、改线中途搭接、射频过渡与地回路、交接证据 | [改版复核](ad-review.md) 对 AD 26 约束和多份网表分别处理。保留未接脚和独立铜岛，拒绝含混导入 |
| [Keitark/pcba-design-skills](https://github.com/Keitark/pcba-design-skills/tree/d41e9996f052016727403236cf0f7476f8f23a1b/.agents/skills) 的 design-and-review-circuit、schematic-humanizer、pcb-layout-review | 可读性和电气正确性分开，先看状态和可布性 | [原理图](schematic.md) 增加关电 SPI 和 ADC 例，板上先试密脚逃线，核插接和运动包络 |
| [ScottJeong/altium-claude-skills](https://github.com/ScottJeong/altium-claude-skills/tree/586ca3db7a9ee3dc5935c38a0a89c7704b6b6b1f) 的 altium-schematic-review、altium-pcb-placement | 先查多部件、内部拉阻和实际引脚。对比器件朝向 | [电路审查](schematic.md) 用电气表复判。机械和零度按实物和插合图验证 |
| [lpp12138/ee-design-skills 的 ee-rf](https://github.com/lpp12138/ee-design-skills/blob/9f5493300b3d6ad112d7271d7f4736b7111e8cd2/ee-rf/SKILL.md) | 分清端口、参考面、去嵌和测量结果的适用范围 | [射频](rf.md) 区分芯片匹配、均匀段、天线和整机。接收已校准的单端口数据 |
| [Arctic2520/lceda-antenna-design](https://github.com/Arctic2520/lceda-antenna-design/blob/f66f46f6a4645ec5adfd405d601fefd1089d4d3f/SKILL.md) 的天线样板、优化与扫参复核 | 比较改板前后、直连与匹配、频带最差值和复算稳定性 | [匹配与实测](rf.md) 在原始采样点回代 LC 候选与公差端点，未移植全波仿真或自动绘板 |

## 2.1 增补的整板与电源经验

| 参考位置 | 采用的做法 | 在本版中的应用 |
|---|---|---|
| [ChengminLi/AI-PCB-layout](https://github.com/ChengminLi/AI-PCB-layout/blob/e1b9a64ac9ac306647fa30094932fb792d17e373/power-pcb-design/references/electrical-layout.md) 的电源布局 | 比较两状态、分开换流与驱动回路、双端 Kelvin 采样 | [五款芯片实例](power-layout.md) 逐一核对厂商图号、不同地脚和取样点。闭环和开关区以实际铜层复核 |
| [studio-edul/pcb-layout-skill](https://github.com/studio-edul/pcb-layout-skill/blob/62921624db3dffdb0afa097f6b270f68acde3c4d/skills/pcb-layout-design/SKILL.md) 与 [power_thermal](https://github.com/studio-edul/pcb-layout-skill/blob/62921624db3dffdb0afa097f6b270f68acde3c4d/skills/pcb-layout-design/references/power_thermal.md) | 分面估算占用、器件近邻、热源和锁定基线 | [整板布局](placement.md) 把禁区、最窄通道、器件朝向和重摆后的坐标复核放到试布阶段 |
| [lpp12138/ee-design-skills 的 ee-power-emi](https://github.com/lpp12138/ee-design-skills/blob/9f5493300b3d6ad112d7271d7f4736b7111e8cd2/ee-power-emi/references/rail.md) | 分开稳态、瞬态和纹波测量窗口 | [压降计算](power-path.md) 沿实际供电和回程分段，留出动态偏差、带宽和温度验证 |

两张表共涉及八个公开项目。统一的回路边长、占用率、温升或避让距离无法覆盖不同芯片、工艺与装机状态。模板保留项目依据，合成案例的门限只用于重现实验。

## 2.2 增补的工程偏好与依据

默认采用居中直出、最短可行路径、电源等宽引出及逐针功能标注。实现与边界分别见 [AD 交互布线与 SMT 规则](routing.md)、[孔壁模型及工艺](power-vias.md) 和 [双面丝印](silkscreen.md)。示意图、走线和丝印测试数据均为虚构案例。数值按实际工艺、板层和厂家约束确定。

## 2.3 的机械层与三维模型

[Mechanical 1 用途](mechanical.md) 和[实体封装 3D 覆盖要求](models.md) 是本 Skill 的新板约定。旧板核对实际层映射。插件界面及默认行为按 [InteractiveHtmlBomForAD 源码](ibom.md) 区分。简化模型按真实料号的机械图或受控尺寸生成，另在 AD 内进行整板装配验证。

## 2.4 的机械层配对与标准阻容感

[层号表](layers.md)为本 Skill 自定规范，名称、翻面和结构导入导出依据 Altium [Working with Mechanical Layers](https://www.altium.com/documentation/altium-designer/pcb/mechanical-layers)。[标准模型索引](rlc.md)基于用户指定的 [zenghi/AltiumDesigner_PcbLibrary 固定版本](https://github.com/zenghi/AltiumDesigner_PcbLibrary/tree/d72edba9eb7e9f5e5062e6f080d5ae86d5c54483)，记录三库中的来源标识、几何测量与疑点。原始 PcbLib、STEP 与提取环境不在发布包中。表内数据用于匹配和预审，元件装板适用性仍须实查。

## 资料优先级

- **元件和原理图**以当前订购后缀的手册、电气保证值、勘误和对应参考板为依据。参见 [TI、ST、乐鑫算例](circuits.md)、[数字与 ADC 反例](schematic.md) 和 [I²C 计算](calculations.md)。
- **板层和净空**按厂商具体天线、评估板、主板和装机边界核查。[天线指南](antenna.md) 列出乐鑫、TI、Johanson、Taoglas、u-blox 和 NXP 的图号与链接。
- **工具行为**按安装版本和实际导出确认。AD 当前操作见 [设计与发布](design.md)。贴片图沿用上一版核过的 [InteractiveHtmlBomForAD 两个快照](ibom.md)。其他分支先用小板核对分组、字段、过滤及底面逻辑。

外部项目的测试成绩、仿真结果和许可证声明仅适用于其各自仓库。本版离线测试使用自带合成样例，不代表用户的板已经通过 AD 验证、制板或无线性能测试。
