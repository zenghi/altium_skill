# 静默读板、比对和局部优化

[使用前的 Skill 版本检查](updates.md)与审板分开执行。静默审板工具不启动 AD、不启动浏览器、不联机、不自动安装模块。先用同版现有导出物或本地快照，再读已保存的文档。若已有一个 AD 窗口包含未保存修改，磁盘文件可能已经过期。保留现场，在已有会话一次采集，避免启动另一实例。后续原生采集、验证和出图集中处理，完成一次后复用结果。没有对应能力时列出仍需本机验证的步骤。

## 直接试跑

以下命令从 Skill 根目录执行，Windows 可用 py -3 -X utf8。每轮指定新的输出目录，不能写到快照中。合成样板可直接用 Python 3.9+ 标准库运行。

```sh
python -B scripts/quiet_board.py assets/quiet/example/demo.snapshot ../demo-check --intent assets/quiet/example/intent.json --quiet
python -B scripts/quiet_board.py "D:/PCB/A.PcbDoc" "D:/Review/A01" --quiet
python -B scripts/quiet_board.py "D:/PCB/A.SchDoc" "D:/Review/S01" --quiet
python -B scripts/quiet_board.py "D:/PCB/A.work.PcbDoc.snapshot" "D:/Review/A02" --intent "D:/Review/intent.json" --before "D:/Review/old.snapshot" --quiet
```

- 直接读取文档需在隔离 Python 环境预装 olefile 0.47。只读支持部分 OLE V6 PcbDoc 和 SchDoc FileHeader。旧文本默认 gbk，可按来源选择 --encoding cp1252 或 utf-8。遇到不支持的记录、乱码或漏件，保留原文件，使用 AD 原生快照和正式导出交叉核对。未保存修改、云端数据及完整 AD 对象关系无法通过磁盘读取。
- PcbDoc 生成 snapshot 子目录，读取可识别元件、焊盘、线、弧、孔、网络和板外形，核对 metadata.csv 的来源及坐标。优先按 Texts6 的位号文字核对源位号，标出来源冲突。缺失和重复位号保留为空，禁止按空位号合并焊盘或规划操作。异形盘和多层叠盘按简化尺寸处理，弧边近似，未完整解析挖孔、铺铜、禁止区、内层电源、规则或 3D。始终不回写二进制。SchDoc 只生成 snapshot/schematic.csv 和说明，按原始字段清点符号、引脚、标签和参数。编译后网络、跨页作用域和 ERC 需独立验证。
- 已有目录按 ADSNAP1 协议读取。原生采集看[AD 桥接](ad-bridge.md)。输出 review.html、top.svg、bottom.svg 供本地评审。报告中的绿色表示候选位置，双面按顶视和底视显示。report.json 记载范围、输入、问题和动作。actual.csv 用于[位置核对](placement-check.md)，actual-nets.csv 用于[端点比对](netcheck.md)，unmapped.csv 保留无网、空脚号等问题。导入表格软件时将位号、网名等按纯文本读取。
- --before 只比较同名板、同来源、同原点和坐标系的两个快照。delta.csv 为记录级增减，忽略行 ID，不直接表示网络连通性变化。对未采集对象另核，更新操作后重导所有受影响的文件。
- --quiet 抑制正常输出。返回 0 表示已处理所列范围，1 表示有复核项，2 表示输入或处理错误，诊断写入标准错误，丢弃不完整结果。供批处理时可重定向日志并检查退出码。没有目标时不推断方向、首段和布线意图。任何返回码都不代表已完成 DRC 或投板验收。

## 如何填写目标

以[合成样例](../assets/quiet/example/intent.json)为结构参考。先读快照，再在快照外建 JSON。board、snapshot_id 和 frame 必须与 metadata.csv 一致。坐标为 AD 固定顶视坐标，单位 mm，不是从图片换算的像素。不能照抄实测结果当作独立目标。

| 字段 | 取数与判断 |
|---|---|
| orientation | 每项给位号、封装、面别、角度、容差和手册依据。pins 为脚号、预期网络及脚相对元件原点的 delta 向量，先根据厂家视角及预期翻面、旋转转换到板坐标。至少两个相异基准判正负和旋转，另加不共线第三脚或 marks 判绕向。marks 使用实测特征及独立来源，不能凭模型文件名推测极性 |
| chips | 所选普通矩形贴片芯片位号。核对首段的中心、方向、宽度、盘外长度和分叉，详见[首段判据](launches.md)。无独立走线的接地盘等单列复核 |
| blocked、clearance_mm、edge_mm | 提出变更时必填。按 [左,下,右,上] 给出完整禁入矩形列表，包括天线、结构、未导出的异形边界和专用布线。所有层保守共用。明确无禁区才用空列表。按[普通规则](defaults.md)和专用规则取严 |
| moves | 仅针对未锁定且原焊盘未发现接线的元件。在 origins 候选中比较 links 所列同网焊盘到固定焊盘直线距离之和。radius_mm 覆盖全器件及工艺占用，保持原角度和板面。没有检查所有器件本体、铜皮或飞线可布性 |
| routes | ids 为本快照两条同面、同宽、同网的相邻普通信号线段 ID。外端要求唯一续接，保留两端不变，仅比较共线或 45° 组合。跳过疑似分支、锁定、重叠和受阻目标。排除调长、差分、射频、首段和特殊回流 |
| stitch | 每段指定 GND、起止坐标和 copper_evidence，需已确认两面同域实铜及禁入区。沿线均分，pitch_mm 默认 3，针对有依据的局部可试 2。起止相同仅提议一个孔。hole_mm 默认 0.30，diameter_mm 默认 0.50。两面有地对象仅作初筛，逐孔检查实际铜连接、反焊盘和最终最大空档 |
| evidence | 每项操作必须写明受控依据。存在无网对象时逐一核查 unmapped.csv，在 unmapped_evidence 记录独立证据。不得为绕过检查填假凭据 |

## 从报告到工作副本

示例预期给出 C1 平移、两条 DATA 线段共缩短约 5.80 mm 和 36 个地孔候选。顶部天线预留处不布孔。示例和 OLE 数据只供评审。候选计算按给定数据预筛，未覆盖的对象无法避让。stitch_coverage 按段列出新增孔数、跳过数、最大中心距和首尾空档，不含已有孔。只有单个候选时，最大中心距为空。另查转角和区段间隔。跳过孔位或操作时可能仍有部分候选，需逐项看清原因、覆盖空档和剩余风险。

只在需要实际编辑时，对来自 AD 的 .work.PcbDoc.snapshot 目录添加 --prepare-plan，生成独立 plan.tsv。单批 1 至 500 条操作，ASCII 位号和网名。严格核对全部候选、区域、业务依据和快照最新性。只将审定后的文件放入相应原生快照目录，按[本机操作协议](ad-bridge.md)在当前工作副本执行一次 ApplyPlan，不自动保存。重铺、重新采集和对比，完成网络、ECO、DRC、3D、CAM 和贴片图检查后再另存定版。
