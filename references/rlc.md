# 电阻、电容、电感的标准 3D 模型

**新项目按[自有库规则](orientation.md)查找。** 封装与 3D 模型优先使用 [zenghi/altium_lib](https://github.com/zenghi/altium_lib)，分别核对，有缺项时先查库内 IntLib，确认无适配项后才外查缺失部分。 阻容感先用 `find_library.py` 筛选，记录实际提交和模型标识。内嵌模型填 USER_PCBLIB，独立 STEP 填 USER_STEP。运行 `check_models.py parts.csv models.csv --rlc rlc.csv` 核三表。极性和首脚另填方向表。

## 仅用于历史项目的三库快照

下文的固定版本、`find_rlc.py`、`--standard` 及异常记录仅适用于旧库。新库同名文件内容不同，不可沿用旧 ID、尺寸和异常结论。 标准源用于选 3D 模型，原理图引脚、铜焊盘、钢网、极性和最大安装高度仍按实际订购料号复核。保留原库，只在项目副本中迁移层对。源库和提取的 STEP 均不随 Skill 分发。

| 类别 | GitHub 固定版本 | 封装条目 | 内嵌 STEP | 常用源封装名 |
|---|---|---:|---:|---|
| R 电阻 | [PCB_PassiveRes.PcbLib](https://github.com/zenghi/AltiumDesigner_PcbLibrary/blob/d72edba9eb7e9f5e5062e6f080d5ae86d5c54483/PCB_PassiveRes.PcbLib) | 6 | 4 | RES_0201、RES_0402、RES_0603、RES_0805 |
| C 电容 | [PCB_PassiveCap.PcbLib](https://github.com/zenghi/AltiumDesigner_PcbLibrary/blob/d72edba9eb7e9f5e5062e6f080d5ae86d5c54483/PCB_PassiveCap.PcbLib) | 8 | 8 | CAP_0201 至 CAP_0805 及四款 CAP_TAN |
| L 电感 | [PCB_PassiveInd.PcbLib](https://github.com/zenghi/AltiumDesigner_PcbLibrary/blob/d72edba9eb7e9f5e5062e6f080d5ae86d5c54483/PCB_PassiveInd.PcbLib) | 9 | 9 | IND_0201、IND_0402、IND_0603、IND_0805 等 |

## 实际核对结果

[索引 CSV](../assets/knowledge/rlc_catalog.csv) 锁定提交 `d72edba9eb7e9f5e5062e6f080d5ae86d5c54483`。核对过三个文件的 Git blob，读取了 PcbLib 复合文档中每个封装的模型 ID、库 Height 和焊盘标记，按 ID 关联内嵌 STEP。21 个 STEP 均已解压并用 Open CASCADE 读取几何、检查有效性及测量原始轴向包络。查到的绑定都在旧 M13。共 23 个条目，Z_REC 展开四行，索引共 26 行。PadMarkers 来自图元标记，只用于发现疑点。

| 状态 | 涉及条目 | 使用规则 |
|---|---|---|
| CANDIDATE | 四款固定片阻、CAP_0603、四款 CAP_TAN 和 IND_0603 | 逐料号复核后才能采用，钽电容另核正端、端头和高度 |
| CHECK_HEIGHT | CAP_0201、CAP_0402、CAP_0805、IND_0201、IND_0402、IND_0805、IND_CD32 | 库 Height 和原始模型 Z 不同。IND_CD32 库高度为 0，模型约 2.1 mm。查安装面、最大公差及库属性，留证后判断 |
| SHARED | IND_1008 | 与 IND_0805 共用同一 ID 和 INDC2012X10L.step，原始尺寸 2.0 × 1.25 × 1.0 mm。禁止按 1008 名称直接选用 |
| MODEL_ONLY | IND_1206、IND_1210 | 各仅查到一个 3D 图元，未见焊盘。原库设置绕 X 轴 90°，原始 Y 分别为 1.3、1.35 mm。只作模型线索，另建并验证焊盘 |
| COLLECTION | Z_REC | 四个模型且未见焊盘，不可作为单个器件封装 |
| NO_LINK | RES_VR_D45mm、RES_VR_Gear | 未检测到内嵌 STEP 绑定。在 AD 查有无其他实体，需要时补模 |

**不要把 RawZ_mm 直接填入 MaxZ_mm。** 原始 XYZ 以 STEP 文件自身坐标为准，实际包络需考虑旋转、偏移、安装面、端头及公差。旧 M13 可能包含其他图元，旧 M14/M15 配对关系与新版不同，按[机械层迁移](layers.md)逐类拆分。

## 复核历史版本的操作顺序

1. 从 `Review/parts.csv` 获取完整 MPN、料号后缀、封装图和修订。区分英制、公制、片阻、MLCC、极性电容和屏蔽电感。查长宽厚、焊端、安装间隙与最大公差。备选料单列。
2. 优先用项目已有的受控库副本，缺文件时按上表取固定版本。在 `Library/Models/RLC/` 保存项目所需资料，保留只读源文件。用 `find_rlc.py` 比对原文件及按**完整源封装名**查找。新修订应重新核对，禁止把不同版本标成已核过的旧版本。
3. 在 PcbLib 中检查实际 3D Body 及模型 ID、零度、端头和极性。匹配时复用源实体，按 M13 顶 / M14 底配对。原模型不适配或缺失时记录原因，按实际料号选厂商 STEP 或[按图建简模](models.md)。同一批次有不同高度时逐个验证，必要时另建修订或最大包络。无法核实时标待补。
4. 从独立来源建立 `Review/rlc.csv`，再核实际 `Review/models.csv`。核对顶放、底放和整板 STEP 后填 ADCheck 和 Evidence。证据需包含高度差处理、安装方向及碰撞结论。未在 AD 验证时填 `?`。

从 Skill 根目录运行下列命令，路径换成实际项目目录。校验原库命令仅针对原始文件，修改过的工作副本会显示差异。

```sh
python scripts/find_rlc.py --verify-dir "<项目>/Library/Models/RLC"
python scripts/find_rlc.py RES_0603
python scripts/find_rlc.py IND_1008
python scripts/check_models.py "<项目>/Review/parts.csv" "<项目>/Review/models.csv" --rlc "<项目>/Review/rlc.csv" --standard
```

前两种查询分别核对三份文件 SHA-256 和单个条目。查询返回 0 表示原文件一致或找到普通候选，1 表示缺失、修订不同或需专项复核，2 表示输入错误。IND_1008 示例预期返回 1。查询结果不能代替真实料号验证。

## 三表字段与判定

使用 [rlc.csv 模板](../assets/project/rlc.csv) 和 [3D 登记表](models.md)。三表按 `Footprint + LibraryRev + MPN` 精确关联，实际封装修订和来源版本分开填。每个组合一行，标准数据禁止从待审模型表反填。

| 字段 | 以 RES_0603 为例 |
|---|---|
| Family | R、C 或 L。常规位号 R1、C1、L1 自动纳入。FB1、RN1 和层次化位号等按实际类别显式登记并人工查漏 |
| Selection | 三库内嵌模型填 USER_PCBLIB，models.csv 中 BodyKind 填 STEP |
| ModelID | `{F00B08AD-2240-4525-999B-C4658214C7FE}`，包含花括号 |
| ModelRev | 上述 40 位提交号。models.csv 的 Source 可写成 `模型编号 版本`，中间一个空格。为保留说明也可另加 ModelID、ModelRev 两列 |
| ModelRef | `PCB_PassiveRes.PcbLib#RES_0603`，两张模型表保持一致。项目派生封装名可以不同，禁止冒用另一个标准名 |
| SizeSource、四项尺寸 | 记录机械图版本及页码。以库零度和安装面 Z=0 记录已核实的 X、Y、MinZ、MaxZ，单位 mm。示例原始尺寸为 1.6 × 0.8 × 0.45 mm |
| ExceptionEvidence | 标准行留空。原库不适用时 Selection 填 EXCEPTION，写明偏离理由、实际替代来源、尺寸与复核依据。例外仍需完整登记模型及 AD 验证 |

启用 `--standard` 时，脚本核对指定库、来源封装、类别、ID、版本及原始零度模型尺寸。仅 CANDIDATE 和 CHECK_HEIGHT 可作未改动的标准模型，后者打印高度提示，需复查实测证据。其余条目不能直接作为标准绑定。改轴向、改变包络、重建或改用其他来源时按实际模型登记例外。脚本列出所有例外供单独审查。

仅使用 `--rlc` 时检查三张表的一致性，可用于其他受控 USER_STEP 或 USER_PCBLIB 来源。省略两项时只查普通 3D 覆盖。以下为虚构数据的三表练习。

```sh
python scripts/check_models.py assets/models/example/parts.csv assets/models/example/models.csv --rlc assets/models/example/rlc.csv
```

登记检查返回 0 表示字段检查通过，1 表示差异或待核，2 表示输入错误。脚本不打开原生工程，也不鉴定截图或实际干涉。
