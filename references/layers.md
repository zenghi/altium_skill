# 机械层规范 · PcbDoc 与 PcbLib 共用

这是本 Skill 给新板、新库选定的层号。AD 按 **Layer Type 和层对关系** 识别用途。先检查类型、图元和输出，再处理现有层号差异。已投产的旧设计保留原映射，升级在副本中验证。

## 层号表

板级 M1–M8 为单层，不随元件翻面。M9 起是元件层对，表内左顶右底。**常用层**在模板中先配置，按需层保留号位。配置了层对不等于每个封装都需要画满说明文字或尺寸。可下载[完整标准表](../assets/knowledge/mechanical_layers.csv)。

| 层号 | AD Layer Type | 配置 | 放什么 |
|---|---|---|---|
| **M1** | Board Shape | 常用 | 成品外环和贯穿挖孔闭环，供贴片图读边界 |
| **M2** | Dimensions | 常用 | 板长宽、定位基准、孔位、缺口、槽宽、圆角与公差 |
| M3 | Fab Notes | 按需 | 板厚、叠层、表面处理、阻抗和特殊制板说明 |
| M4 | Assembly Notes | 按需 | 整板装配顺序、料件方向注意事项和工艺说明 |
| M5 | V Cut | 按需 | 拼板 V 槽中心和分板说明 |
| M6 | Route Tool Path | 按需 | 仅放板厂要求的铣刀路径，保留 AD 系统名 |
| M7 | Board | 按需 | 结构基准、机壳和天线参考投影、其他板级说明 |
| M8 | Sheet | 按需 | 图框和标题栏 |
| **M9 / M10** | Component Outline | 常用 | 封装本体真实俯视外框，表达实际占位与异形特征 |
| **M11 / M12** | Assembly | 常用 | 装配图轮廓、1 脚、极性、缺口和插口方向 |
| **M13 / M14** | 3D Body | 常用 | STEP 或简化三维实体，含必要的突出、穿板部分 |
| **M15 / M16** | Courtyard | 常用 | 本体、外伸引脚及焊盘外围加装配余量，闭合 |
| **M17 / M18** | Designator | 常用 | 装配位号 `.Designator` |
| M19 / M20 | Value | 按需 | 装配值或参数 `.Comment`，先查实际字段内容 |
| **M21 / M22** | Dimensions | 常用 | 封装尺寸图，本体长宽、端距、焊盘尺寸、间距和孔距 |
| M23 / M24 | Component Center | 按需 | 贴装中心参考十字，独立核查坐标文件原点 |
| M25 / M26 | Glue Points | 按需 | 工艺点胶位置 |
| M27 / M28 | Coating | 按需 | 涂覆范围和约定 |
| M29 / M30 | Gold Plating | 按需 | 选择性镀金要求 |
| M31 / M32 | Die | 按需 | 裸片焊盘及实体 |
| M33 / M34 | Wire Bonding | 按需 | 键合线，交旧版本前核实支持情况 |

**尺寸分两套。** M2 为单层 Dimensions，基准统一到整板受控原点或结构定位特征。M21/M22 为配对 Dimensions，在库局部坐标标注。用真实尺寸对象，禁止把修改后的显示文字当测量值。关键尺寸给出处、单位与公差。封装尺寸层默认关闭，避免整板重复标注。

**外框、装配与庭院分三层。** 本体外框照机械图，装配轮廓以识别方向为主，庭院按本体最大外廓和所有突出焊端、焊盘的并集外扩。余量由贴装、返修和装配工艺确定，不能用固定数值包办。三者可以局部重合，但保持各自用途。异形件另核插拔、开盖和工具行程。铜箔、焊盘、阻焊、钢网、丝印及真实 Keepout 使用 AD 对应对象和专用层。M7 的投影与庭院都不代替电气禁布或间距规则。

## 建立模板与翻面试验

1. 在 PCB 和库编辑器空闲时按 `L` 打开 `View Configuration`。右键选择 `Add Mechanical Layer` 建立板级单层，选择 `Add Component Layer Pair` 建立顶底层对。逐项设 Layer Type、层号和顶底面，检查已有类型和占用。不要靠相似的图层名推断配对。
2. 先在 PcbLib 顶面按零度画一次。例如极性电容在 M9 画本体，M11 标正端，M13 放实体，M15 围住焊盘及本体并留余量，M17 放位号，M21 标关键尺寸。复核引脚 1 和真实极性定义。底面不要再复制第二套。
3. 在测试 PcbDoc 放置一颗顶面元件和一颗同型号底面元件。移动中用 `L` 翻面，核对 M9→10、M11→12、M13→14、M15→16、M17→18、M21→22 和所有启用的可选对。检查底视图文字、极性、孔位、模型朝外及安装面。翻回后核原点、旋转、网络和数量。更新库后复查已放置的底面件。
4. 通过版图检查后，在源 PCB 用 `Tools → Export Mechanical Layers` 存 `*.stackup`。目标 PCB 用 `Tools → Import Mechanical Layers` 导入并复读。这一操作传递机械层结构，图元内容和真实铜叠层另行核实。不要把 CSV 改名作 AD 模板。
5. IPC-4761 可能自动创建 Capping、Filling 及 Covering、Plugging、Tenting。保留系统类型与图元，遇到占号先查旧输出，再为自动层分配空闲号位并记录。其他专用层也单独登记，保留人工复核结果。

## 旧库迁移

[指定的阻容感库说明](https://github.com/zenghi/AltiumDesigner_PcbLibrary/blob/d72edba9eb7e9f5e5062e6f080d5ae86d5c54483/README.md) 允许 M13 混放元件图形及 3D Body，旧 M14/M15 是一组顶底层。**不能直接把旧 M14 当底面模型，或把旧 M15 当庭院。**

- 保存旧库、测试板、层表和输出快照。在副本中清点对象类型、面别与用途。目标层已占用时先转存冲突图元到空闲临时层并保留映射，确认无遗漏才重配层对。不要清空原库或整层交换。
- 保留真正的顶面 3D Body 在 M13，按所处面将本体线、装配方向、位号和尺寸拆入各自层对。未知图元逐个确认。依据实际焊盘重新检查庭院。原库只有 3D 的条目要另外建焊盘并按手册复核，见[阻容感核对](rlc.md)。
- AD 从库放置或跨库复制时优先匹配已定义的 Layer Type。无合适类型时还可能按层号匹配或新增层。检查 N/A、额外单层及错配，尤其是两组 Dimensions 和旧 M14/M15。对照迁移前后焊盘号、位置、孔槽、开窗、原点、模型 ID 和高度，另存派生修订后再更新目标板。

## 独立登记与输出

开工生成 `Review/layer-plan.csv` 作为目标。以 [layers.csv](../assets/project/layers.csv) 格式从 AD **独立**记录板的 `Review/layers.csv` 和库的 `Review/library-layers.csv`。多份库分开存档。Role 取目标表中的用途代码，Scope 填 Single 或 Pair，LayerType 照录类型，TopOrSingle 和 Bottom 填实际数字，单层的 Bottom 留空。Evidence 填文件、修订和截图或复核记录位置。库表记录配置的元件层对和误用的板级层，不把空的系统预留层当作图元。

从 Skill 目录运行以下示例，审查项目时替换为实际清点表。

```sh
python scripts/check_layers.py assets/layers/example/board.csv
python scripts/check_layers.py assets/layers/example/library.csv --library
python scripts/check_layers.py assets/layers/example/fault.csv
```

前两条返回 0，故障样例返回 1。0 仅代表登记符合标准，1 表示差异或需确认的扩展，2 表示输入错误或空表。工具不解析 AD 二进制。库查六组常用层对，板另查 M1、M2。旧工程有意保留的映射可记录差异及验收依据，不为消除报告而强改。

| 交付物 | 打开或选取 | 发布前核查 |
|---|---|---|
| [交互贴片图](ibom.md) | 选 M1 读板框 | 逐个核对内孔、缺口和弧段，留意外部封装污染 |
| 制板与尺寸图 | 尺寸图叠 M1、M2，按需加 M3、M5 | 实际 [Board Shape 和 Cutout](mechanical.md) 与钻铣数据一致。自动 Gerber Board Profile 取自真实板形，避免与 M1 叠出双线 |
| 顶底装配图 | M11 + M17 或 M12 + M18，可加对应值层和 M4 | Draftsman 可将 Assembly 选为 Geometry Source。核首针、镜像、变体、位号重复及遮挡 |
| 板面印字 | Top / Bottom Overlay | 检查[逐针丝印](silkscreen.md)、可见性、阻焊避让和实际 CAM |
| 结构合装 | M13/M14 实体与整板 STEP | 剖切核最大高度、板下引脚、外壳和干涉，另跑适用的 Component Clearance |
| 内部封装图 | M9/M10、实际焊盘与 M21/M22，按需叠庭院 | 检查局部基准、尺寸和公差，不把标注加入生产铜层或板框 |

依据见 Altium [机械层、层对类型和迁移](https://www.altium.com/documentation/altium-designer/pcb/mechanical-layers)、[3D Body](https://www.altium.com/documentation/altium-designer/pcb/3d-bodies) 和 [Placement 规则](https://www.altium.com/documentation/altium-designer/pcb/design-rule-types/placement)。
