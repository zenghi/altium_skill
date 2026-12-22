# {{board}} · {{rev}} · {{variant}}

当前阶段为方案草拟，未放行。每轮工作更新本页，填入已知信息和证据。空表与占位符都代表待核对。

本轮检查模块为 {{topics}}。先读 `Review/{{rev}}/{{variant}}/checks.csv`，在设计前将适用条件写入图纸与规则，实施后按同一条目的判据和证据回查。

## 开工顺序

1. 确认设计目标、供电、外部接口、板框及工艺边界。先算电源预算和关键接口，再确定核心料号及封装。
2. 在 AD 新建或从已批准模板创建 PCB Project，保存到 `AD/`。首张图画系统框图和跨页接口，随后完成电源、控制、接口、调试页。按实际复杂度合并小板图页。
3. 默认用 Mechanical 1 保存成品板框和贯穿挖孔轮廓，另建真实 Board Shape 和 Board Cutout。每个实体封装至少配一个有尺寸依据的 3D 模型。先把最难的器件放入测试电路，验证映射、叠层、逃线和结构。方案可行后再展开全板。用本项目选定的约束入口建立规则。
4. 对应变体的核对表在 `Review/{{rev}}/{{variant}}/`。实际导出到 `Outputs/{{rev}}/{{variant}}/` 各子目录。换版或换变体时另建目录。

## 设计输入

| 主题 | 已确认或暂定 | 来源 / 缺失影响 |
|---|---|---|
| 用途、成功标准、首板数量 | 待定 | |
| 供电范围、峰值、反接、浪涌、断电行为 | 待定 | |
| 控制器、通信速率、接口电平与线缆 | 待定 | |
| 尺寸公差、原点、孔槽、外壳、上下限高、插拔 | 待定 | |
| 温度、湿度、ESD、EMC、绝缘、安规 | 待定 | |
| 预算、禁用料、库存、可替代范围 | 待定 | |
| 板厂与贴片厂、叠层、工艺、拼板、组装方式 | 待定 | |
| 测试方式、烧录口、交付文件、变体差异 | 待定 | |
| AD 版本与 build、库来源、规则入口、插件来源与版本 | 待定 | |

## 首轮工程结果

- 系统框图和功能分区
- 电源树与热预算，详见 `Review/power.csv`
- 接口针表与保护拓扑，详见 `Review/interfaces.csv`
- 器件候选及封装状态，详见 `Review/parts.csv` 与 `Review/pins/`
- 外形、缺口、贯穿挖孔和钻孔逐项填 `Review/outline.csv`。核对真实板形、3D、CAM 与 InteractiveHtmlBomForAD 的 Mechanical 1 输出
- 按 `Review/layer-plan.csv` 建立机械层。M2 板尺寸，M9/10 外框，M11/12 装配，M13/14 实体，M15/16 庭院，M17/18 位号，M21/22 封装尺寸。按实际配置独立填 `Review/layers.csv` 和 `Review/library-layers.csv` 并留翻面证据
- 所有封装与 3D 先查 zenghi/altium_lib 的独立库及集成库，缺项才外查。按位号在 `Review/orientation.csv` 记录来源、正负极、首脚、映射和翻面证据。阻容感另填 `Review/rlc.csv`，用 `--rlc` 对照
- 每种封装、库修订和料号在 `Review/models.csv` 登记 STEP 或简化 3D Body。模型文件放 `Library/Models/`。逐项核对原点、高度、正反面和干涉
- 关键连接，详见 `Review/connections.csv`
- 驱动权、启动与掉电状态，详见 `Review/states.csv`。最坏边界与裕量入 `Review/budget.csv`
- 独立预期端点填 `Review/{{rev}}/{{variant}}/expected.csv`。导出实际网表另存，不从实际结果反推预期
- 若含 rf 模块，先画分层净空图，再填同一变体目录中的 `clearance/`、`rf/paths.csv` 和 `rf/tuning.csv`。原始测量另存输出目录的 RF 子目录
- 大电流电源与回流优先短宽直连，必须换层时优先就近并联双孔或多孔。记录各处的层跨、前后孔数、最窄铜宽、单孔保留原因及压降和温升验证状态
- 普通机械通孔默认采用 **0.30 / 0.50 mm**（AD 孔径 / 焊盘外径），两项都是设计下限。优先选板厂常规无附加费工艺，板厂要求更大时从严。 核单边名义孔环至少 0.10 mm，复查实际过孔清单、钻孔文件与板厂报价
- 层叠候选、规则和可制造性，详见 `Review/rules.csv`
- 先在 `Review/layout.csv` 记录固定件、分区、朝向、近邻、返回路径、热源和试布顺序。将独立目标和实际坐标分别写入变体目录中的 `placement/constraints.csv` 与 `placement/actual.csv`
- 变体目录中的 `routing/pads.csv` 和 `routing/tracks.csv` 分别记录独立出线目标与实际线段。`routing/vias.csv` 对比孔组，`routing/review.csv` 记录改前改后及保留绕行的原因。复核两端中心直出、电源首宽和最窄位置
- 测试点、调试过孔、通孔排针按使用面逐针标功能。变体目录的 `silkscreen/expected.csv` 由独立针表与测点表建立，`silkscreen/actual.csv` 由实际板端网络、丝印 CAM 及装配视图复核
- 若含 power 模块，逐状态登记 `power/loops.csv`。单路供电往返压降用 `power/path.csv`，多路按电源轨和工况另存。附最小换流环、敏感采样路径和板层截图
- 当前最重要的待决事项与下一步

## 决策记录

| 日期 | 问题 / 风险 | 已知依据 | 选择与代价 | 影响对象 | 关闭条件 |
|---|---|---|---|---|---|
| | | | | | |
