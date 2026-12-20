# 布局坐标与去耦距离预筛

在布局后、改板后或收到机械更新时，独立建立约束表和实际点表。默认以顶视板坐标、毫米和角度表示。下方数据全为虚构，距离与角度门限只能来自具体项目的机构图、参考布局或已确认的工程预算。

## 统一坐标后再比较

1. 从结构基准和厂家应用图填 [constraints.csv](../assets/placement/constraints.csv)，给每条约束填写依据 `Source` 和板面 `Side`（顶面 F、底面 B）。结构图若以插合面或定位柱为基准，先按受控封装的原点偏移、放置旋转与翻面关系换算。
2. 保存目标 PCB，从实际器件属性、焊盘属性或核实过的只读提取结果填 [actual.csv](../assets/placement/actual.csv)。器件位置取库原点（Ref X/Y），不可混入吸取中心或 1 号焊盘坐标。焊盘取板上实际中心，保留脚号前导零。受控的底面翻转和角度换算只做一次，先用非对称基准点验证。
3. 两表的 `Frame` 填同一个非空基准编号，关联板号、修订、变体、原点、X/Y 正方向、观察面、零度与旋转正方向。示例 `DEMO_A_Base_BL_XR_YU_TOP_CCW` 对应板左下原点，X 向右、Y 向上、顶视逆时针为正，零度沿用对应库定义。脚本只核对编号相同，不能识别坐标换算或单位填写错误。
4. 两表均为 UTF-8 逗号分隔，表头含单位，不增删列。数值填十进制，整数和小数部分各至多九位，禁止单位后缀。原数据为 mil 时先乘 0.0254 换算 mm，保留原始数据与转换记录。每个实际点只列一次。位号忽略大小写，Pad 区分大小写。同号实体先在两表中按坐标与位置建立唯一标记，保留映射，不要改动源库编号。

## 两种检查

| 模式 | constraints.csv | actual.csv |
|---|---|---|
| PLACE | RefA 为位号。X_mm、Y_mm 是目标原点，PosTol_mm 为非负径向容差。Angle_deg 为目标放置角，AngleTol_deg 为 0 到 180 度的非负偏差限 | Designator 填位号，Pad 填 `@REF`。填写实际 Side、X_mm、Y_mm、Angle_deg |
| PAIR | RefA、PadA 与 RefB、PadB 指定两个同面焊盘。Min_mm 和 Max_mm 至少填一项，允许恰好等于限值 | 每个焊盘一行，填实际 Designator、Pad、Side、X_mm、Y_mm。Angle_deg 留空 |

无关列留空。原点误差按 `√(ΔX² + ΔY²)` 判断，角差取圆周短弧。PAIR 仅比较同一指定面的焊盘中心直线距离。上下限写在同一行。同一约束重复、实际点缺失、基准冲突或格式错误返回 2。侧别、位置、角度或距离不符合返回 1。返回 0 只说明输入的筛查项符合，核对报告中的点覆盖数并查清未覆盖项。

## 用去耦回路检验

```sh
python scripts/check_placement.py assets/placement/example/constraints.csv assets/placement/example/actual.csv
python scripts/check_placement.py assets/placement/example/constraints.csv assets/placement/example/fault.csv
```

示例为 J1 原点和三个焊盘对。正常表里 J1 的 359.5° 相对目标 0° 只差 0.5°。故障表中 J1 面别和姿态错误，U1 的 VIN 到 C1 正端仍满足约束，但 C1 回程端至 PGND 从 1 mm 变为约 2.236 mm，另有 SW 与 FB 指定端点过近，共三条异常。

**复核实际铜层。** 分别追踪 VIN 与 PGND 的铜路径、过孔、窄颈和参考层，查看换流环面积及 SW 铜与反馈线的整段间距。两个端点靠近依然可能绕路或跨越开槽。此工具不测铜边净距、真实线长、回流阻抗、环路电感、全板覆盖或 3D 干涉，也不替代 AD 批量 DRC 和样板验证。
