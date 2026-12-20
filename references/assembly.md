# 交互贴片图离线核对

工具读本地文件，不运行 HTML 中的脚本，也不上传设计。以下命令从 Skill 目录运行。可把所有路径换成绝对路径，Windows 用 `py -3` 代替 `python`。保留原始导出文件，对格式调整另存副本，记录来源、列映射及排除条件。

## 1. 只有 HTML 就先清点

```sh
python scripts/check_assembly.py --html "D:/Board/Ctrl_IBOM.html" --list
```

核对 [两个上游快照](ibom.md) 的压缩数据。列出顶底分组和被排除位号，校验全板、分面与合并视图的位号集合、数量、重复项、封装索引、板框线段是否存在、表内元件是否有本面焊盘。压缩数据损坏、未知行结构或无法辨认的分支要按实际版本复核。内部一致仍可能错版或漏料。

## 2. 用独立基准查漏件、错面和混料

取目标变体核准的配置、器件表、PCB 清单和工艺分工，建立 [assembly.csv](../assets/project/assembly.csv)。每个板上物理位号一行，包括不装、手焊、带位号的测试点和定位对象。不要从待检查的 HTML 自己生成标准答案。异封装替代产生同位号多实例时，保留原始数据，按位置和变体单独审查。脚本会标为冲突。

| 列 | 填写约定 |
|---|---|
| Designator | 展开后的单个位号，比较时忽略字母大小写。不要填范围、多个位号或问号 |
| Footprint | PCB Pattern 精确名称 |
| Comment、Value | 分别是 PCB Comment、原理图 Value。以导出副本预期值填写，允许空列。发布版只对比 Comment。新版没有原理图仍要保留预期 Value 并查清差异 |
| MPN | 实装件用完整订购号，非唯一时在核对副本中用一致的“厂商+订购号”。同一贴片图行包含不同 MPN 会报告混料风险，需按批准替代清单复核 |
| Side | 顶面 F、T、Top、TopLayer，底面 B、Bottom、BottomLayer |
| Fitted、IBOM、PnP | 依次是该变体实装、出现在目标 HTML 待贴表内、出现在机贴坐标表内。分别填 1 或 0 |
| Reason | 任一标志为 0 时注明原因。未装件三个标志都填 0。手焊件可填 1,1,0。分工位贴片图按该站范围设 IBOM |

```sh
python scripts/check_assembly.py "D:/Board/assembly.csv" --html "D:/Board/Ctrl_IBOM.html" --bom "D:/Board/BOM.csv" --pnp "D:/Board/Place.csv" --list
```

- `--bom` 可选，使用**单板实装 BOM**，列名为 `Designator,Quantity,Footprint,MPN`。合并行如 `"R1,R2",2,R0603_IN,DEMO-R`。数量不含拼板倍数和损耗。独立包装、线束、散装附件和采购替代清单另核。原始实装输出发现 DNP 应报告差异，勿通过手工删除来放行。
- `--pnp` 可选，输入机贴清单，含 `Designator,Footprint,Layer,Rotation` 及一对坐标。若多对并存，按 Mid X/Y、Center X/Y、Ref X/Y 顺序读取首对。要检查指定基准，就在复核副本里只保留选定坐标对。单位 mm，角度用度，小数点用点。允许后缀 `mm` 和 `°`。检查数值格式、同面中心完全重合、位号、面和封装。人工复核原点、坐标值、单位、旋转、底面变换与偏心件。不会自动推算实际吸取点。
- CSV 使用 UTF-8（可带 BOM），首行直接写字段名，可用逗号、分号或制表符分隔，列名区分大小写，可含额外列。中文列名、不同编码、带说明头的 AD 导出或 XLSX 先转为该格式，保留位号前导零，勿更改料号、值或单位而不留记录。
- 退出码 0 表示已检查字段一致，1 表示有差异，2 表示输入、结构或读取失败。若 HTML 大于 64 MiB，或展开超过 32 Mi 个 UTF-16 代码单元或一百万个字典条目，请关闭网络、走线与区域后重导。工具不验证脚本是否能渲染、板框是否闭合、实物方向、完整网络、变体来源或文件新旧。必须再离线打开实际成品图按 [插件验收流程](ibom.md) 抽查和签核。

## 3. 跑通合成样例

```sh
python scripts/check_assembly.py assets/example/assembly.csv --html assets/example/master.html --bom assets/example/bom.csv --pnp assets/example/pnp.csv --list
```

把 `master.html` 换成 `release.html` 可测旧版结构。两份 HTML 仅含合成压缩数据和说明，没有交互查看器或可加工几何。预期全板 6 个位号，R9 禁装，J1 手焊，贴片图顶 4 底 1，实装 5 件，机贴 4 件。示例中 C1 与 C2 规格不同，必须分行。把 PnP 副本中的 D1 改为 Top，预期返回 1 并提示 D1 错面。
