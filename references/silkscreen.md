# 测试点、调试孔与排针功能丝印

默认要求**每个测试点、用来调试或测量的过孔、每一根信号排针都能在使用面读出功能**。通孔排针、预留插针孔、未装调试口也在范围内。普通走线换层孔、散热孔、接地缝合孔不逐孔加字。某孔一旦指定为测点，就列入测点清单。空间不够时先调位置、缩短功能名或加清晰引线。无法印刷的点列明位号、针号、原因和替代图，保留为缺标或已批准例外，不能计入板上已标数。

## 1　先定谁在板子的哪一面读

| 对象 | 功能说明 | 复核重点 |
|---|---|---|
| 测试点 | 例如 `TP1 VREF`、`TP2 3V3`、`TP3 nRST`。可分开放位号与功能名 | 从示波器探测面看，能认出信号及邻近地。只印 TP 编号无法说明用途 |
| 调试过孔、焊线孔 | 例如 `SWDIO`、`SWCLK`、`BOOT0`、`GND` | 指明探测面、焊线面或插针面。核实开窗、表面处理、支撑和探针可达。不能为测量随意打开盖油或在高速网加长支线 |
| 通孔及贴片排针 | 每针标 `3V3`、`GND`、`TX`、`RX` 等，另标 1 脚。必要时加方向、电压域、极性、接口名 | 板端 TX 为本板发送，RX 为本板接收。供电输入与输出按设计标明，例如 `5V IN`、`3V3 OUT`。不用笼统 VCC 混淆不同电压 |
| 双排及上下插接 | 按封装实际脚序逐行对应。NC、保留和缺针防呆分别标识 | 从规定的插合面确认首针、行列及朝向。翻到焊接面再读一遍。两面都需操作时分别核对，不凭想象套用奇偶顺序 |

示例为假设的板端 3.3 V UART。J3 是位号，▲ 独立标记第 1 脚，文字和对应孔沿同一列排布。量产时按真实脚序、逻辑电平和供电方向重新生成。

```text
  J3   UART 3V3
  ▲
  1     2     3     4
  □     ○     ○     ○
 3V3    TX    RX   GND
```

## 2　在 AD 内把功能和实物对上

1. 从编译后的原理图、接口针表、PCB 实际焊盘网络与 Testpoint Manager 交叉清点。逐个补入预留排针、单焊盘测点和指定探测过孔。裸板测试和装后调试分别查，不能从过滤后的 BOM 确定总数。做板前在接口表写明板端视角和信号方向。
2. 在实际操作面的 **Top Overlay / Bottom Overlay** 放置功能文字，尽量贴近对应引脚和器件外缘。通用库保留位号、轮廓和首针，随项目变化的功能名在 PCB 端维护。更换封装、换针、翻面、移动和 ECO 后重新对位。不同变体共用同一裸板时避免印上互相冲突的固定功能。
3. 按板厂能力核最小字高、笔画、间距和极性标记。查看丝印与阻焊开窗、露铜、钻孔、板边、V-cut 及其他字符的距离。批量 DRC 启用相关丝印规则。把最终顶底丝印 Gerber 与阻焊、钻孔和板框叠看，检查字符被裁切、断笔或归属模糊。底面按实物底视阅读，防止二次镜像。
4. 结合装配图、3D 外形或实物，从插线和探测方向核排针塑壳、插头、电池、屏蔽罩和探针遮挡。留同版截图或图号。无最终 CAM 或装后证据时将对应项标待验证。板面受限时可将一列文字移至可读区域，以无歧义引线对应针脚。
5. 交付每面应标数、已核数、缺失、错网、错面、遮挡、例外和证据。归档时附顶底面视图，标清板号、变体、版本与观察方向。贴片图另按[导出指南](ibom.md)核实。

## 3　用两张独立表对账

新项目在 `Review/<修订>/<变体>/silkscreen/` 下生成两张 UTF-8 表。每个目标面一个记录，位号、针号、面别组成唯一键。无位号的过孔用稳定审查编号配合坐标和层跨定位，例如 `V8`，单点 Pin 可用 `1`。Frame 对应同一板号、修订、变体与观察约定。F 为顶面，B 为底面。

- [expected.csv](../assets/silkscreen/expected.csv) 从独立针表或测点计划填写。Kind 可选 TP、DEBUG_VIA、HEADER。Ref、Pin、Side、Net 分别取位号、实际针号、使用面和完整工程网络名。Label 为批准的板上功能文字，Source 写图页或依据。每个排针在每个要求标注的面上恰有一个 First=1，其余为 0。无连接针的网名可约定为 `<NC>`。
- [actual.csv](../assets/silkscreen/actual.csv) 从实际 PCB、丝印 CAM 及装配视图独立填写。Net 取实际焊盘网络。Text 按印刷功能文字抄录，区分大小写，缺印留空。FirstMark 填对应点位是否有首针标记。Readable、Clear、Visible 分别记录字形可读、无间距冲突和装后可见。1 表示是，0 表示否，? 表示待查。Evidence 给出可回查的同版文件、视图和位置。脚本只查证据字段是否填写，实际内容需核实。
- 脚本按两个表中登记的对象核对。若两表同时漏掉某一针仍可能通过，因此先独立核总针数和点位数。对照全板网表核实同名网和变体。返回 0 表内符合，1 有差异或未确认，2 输入有误。示例故障含位号代替功能、调试孔错面、首针标记缺失、TX/RX 对调和 GND 缺字。

```sh
python scripts/check_silkscreen.py assets/silkscreen/example/expected.csv assets/silkscreen/example/actual.csv
python scripts/check_silkscreen.py assets/silkscreen/example/expected.csv assets/silkscreen/example/fault.csv
python scripts/check_silkscreen.py --html assets/silkscreen/example/demo.html
```

最后一条只读提取 InteractiveHtmlBomForAD 的 `pcbdata.silkscreen.F/B` 文字，列出面别、类型、插件位置和原文。返回 0 代表提取到了文字，1 为无文字，2 为无该数据或解析失败。隐藏字、条码、转成图元的字和部分字体可能无法列出。插件坐标不能直接当作 AD 坐标。相同文字可能对应多个引脚，不能靠搜索到 TX 或 GND 就判定整板齐全。

参考 [InteractiveHtmlBomForAD 文字解析](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/ecad/AD10.js#L674-L732)、[AD 测试点管理](https://www.altium.com/documentation/altium-designer/pcb/adding-testpoints) 与 [AD 批量 DRC](https://www.altium.com/documentation/altium-designer/pcb/drc/setting-up-running)。
