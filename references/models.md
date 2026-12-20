# 封装 3D 覆盖检查

先从实际工程和库独立整理 [parts.csv](../assets/project/parts.csv)，含 DNP、备选料和测试点，按相同范围填写 [models.csv](../assets/project/models.csv)。两个 UTF-8 CSV 以 `Footprint + LibraryRev + MPN` 精确匹配，保留版本与料号后缀。相同组合多位号只登记一次，多个实体共同构成封装时记录模型组合和总包络。实际物料缺 MPN 时先查料，不能用豁免标记代替。

| BodyKind | 登记方式 |
|---|---|
| STEP | ModelRef 填受控 STEP 文件路径或模型修订 ID。Source 记录供应商和图纸版本。自建包络需注明简化范围。 |
| BODY | ModelRef 填 AD 简化 3D Body 名称或集合 ID。Source 记录尺寸依据、页码和版本。 |
| BARE | 仅用于无独立实物的封装，如裸铜测试点。两表 MPN 均填 `NO_PART`，Source 写明原因，ModelRef 和尺寸留空，parts.csv 的 Manufacturer、BodyMaxZ_mm、STEPSourceRev 留空。DNP、螺柱、屏蔽罩或暂时无模型的实物均不可豁免。 |

实物按库零度姿态记录 X/Y 总尺寸，单位 mm。以安装面为 Z 零点，向器件侧为正。MinZ_mm 可因引脚穿板为负，MaxZ_mm 须高于 MinZ_mm。若清单给出 BodyMaxZ_mm，沿用同一基准，登记包络须覆盖该高度。OrientationDatum 写明一脚、极性或插接方向。

在 AD 按[结构验收流程](library.md)复核实际模型。ADCheck 填 `1` 已核通过、`0` 失败、`?` 待核。BARE 也要确认无实物。Evidence 填可复查的截图、测量或评审记录位置。**脚本只核对登记内容**，不打开 AD 工程、STEP 或证据文件，不能证明模型已嵌入、几何准确或无装配干涉。

从 Skill 目录运行，实际使用时替换为项目两表路径。示例、料号与证据均为虚构。

```sh
python scripts/check_models.py assets/models/example/parts.csv assets/models/example/models.csv
python scripts/check_models.py assets/models/example/parts.csv assets/models/example/fault.csv
python scripts/test_models.py
```

退出码 0 表示登记覆盖且字段检查通过，1 表示差异或未验证，2 表示输入、表头或独立清单错误。修正库或装配版本后重新导出清单并复查。

## 阻容感优先取用标准模型

按[指定三库和异常条目](rlc.md)查询。将来源单独登记在 `rlc.csv`，执行 `check_models.py parts.csv models.csv --rlc rlc.csv --standard`。在实际 PcbLib 和测试板上按[机械层表](layers.md)核实 M13/M14 层对与模型翻面。标准模型不能覆盖最大包络时记录偏差并补建。

## 手册有尺寸但没有 STEP 时

外形能用长方体合理表达的器件，可以在 AD 内建立拉伸体，或运行随附的 [STEP 简模生成器](../scripts/make_body_step.py)。以下参数仅用于复现虚构的 [DEMO_R 示例](../assets/models/example/DEMO_R.step)。在项目中把输出换成 `Library/Models/` 下的全新文件，脚本拒绝覆盖。不能把示例尺寸当成某种封装的通用值。

```sh
python scripts/make_body_step.py Demo_R.step --x 1.65 --y 0.85 --z-min 0 --z-max 0.55
```

- 输入单位均为 mm，X、Y 是总尺寸。`--cx` 和 `--cy` 为本体中心相对封装原点的偏移，默认都是 0。Z 上下限相对顶面安装基准，例如离板 0.1 mm、厚 1.2 mm 时填 0.1 和 1.3。模型已经包含偏移，导入后核对实际坐标，避免再次叠加。
- 生成的是一个有六个平面的 STEP 实体，适用于简单矩形包络。引脚、悬空、孔洞、插口、异形凸起和运动空间需另建、另核。圆柱体、排针、连接器等按[封装分类示例](library.md)使用原厂模型或多个 AD 实体。
- 在实际 PcbLib 中嵌入或关联模型，切到 3D 校验尺寸、安装面、原点、方向及翻面。尚未导入时填写 `ADCheck=?`。没有可信尺寸时交缺失清单，勿生成任意占位体。
