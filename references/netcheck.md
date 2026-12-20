# 把原理图的设计意图与实际端点逐脚核对

适用于画图后、ECO 后及改版复核。先从手册、接口针表和原理图意图建立预期清单，独立提取实际清单。若从待查工程复制出两份表，即使完全相同也无法发现原设计接错。网表、布铜和制造证据的差别见 [改板与复测](ad-review.md)。

## 建立输入

- [空表](../assets/nets/endpoints.csv) 每个电气端点一行，逗号分隔，仅 `Net,Designator,Pin` 三列。Designator 用层次展开后的物理位号，Pin 用确认映射后的实际焊盘号。比对时位号转大写，网名与焊盘号区分大小写，保留前导零。空值、未标注位号、文件内大小写冲突和重复端点会报错。
- 明确未连接的脚在 CSV 的 Net 填 `<NC>`，每脚独立。普通 `NC` 按真实网名处理。导出缺少某脚不能自动推定该脚未接。先回看实际图纸、引脚与 PCB，再另存补充证据和有依据的归一表。保留 EP、未安装件的铜焊盘、屏蔽脚及所有分支。多个同号焊盘须逐个核实实体连接，之后才可在副本中合成一个端点。
- `.net` 支持 [经典 Protel 文本子集](../assets/nets/actual.net)。前置元件块可省略。若有，每个方括号独占一行，块内第一非空行为唯一位号，其他元件属性不参与检查。随后每个网络用独占一行的圆括号包围，块内依次为网名和每行一个 `位号-焊盘号`，仅允许一个 ASCII 连字符作分隔。带连字符的位号或脚号需从独立字段核对后使用 CSV。遇到二进制、附加头尾、不同语法或有歧义的块，先检查原文件，勿直接跳过不识别的数据。
- 两输入可分别使用任一支持格式。默认 UTF-8，可带 BOM。两个输入同为 GBK 时加 `--encoding gbk`，只有实际文件是 GBK 时加 `--actual-encoding gbk`。表格编辑器导入时将所有列设为文本，防止焊盘号或网名被转换成数字和日期。

## 运行和判断

从 Skill 根目录运行，Python 3.9+，无第三方依赖。

```sh
python scripts/check_nets.py assets/nets/expected.csv assets/nets/actual.net
python scripts/check_nets.py assets/nets/expected.csv assets/nets/fault.csv
python scripts/check_nets.py "D:/Board/expected.csv" "D:/Board/Exported Ctrl.Net" --actual-encoding gbk
```

第一个虚构示例的 8 个端点分属 3 条网，返回 0。第二个示例故意把 `C1.1` 从 3V3 接到 GND。端点数与网络数都没变，但去耦电容两端接地，脚本返回 1 并定位到换网端点。拆网、并网提示描述成员的去向和来源，不直接证明实体铜短路或断线。

| 返回码 | 判读和动作 |
|---|---|
| 0 | 两份输入所列端点和网名一致。另核两边都未列出的脚、设计覆盖范围、器件值、连线规则和实物导通。 |
| 1 | 双向差异，包括漏脚、额外脚、换网。若端点集合完全相同且新旧名称没有被复用，提示疑似纯改名。复查接口标签、约束作用域和测试程序后再接受变更。 |
| 2 | 输入不可可靠比较。按路径和行号核实编码、格式、重复位号或端点。禁止直接去重。 |

**实际铜层要保留连通块身份。** AD 的 `Create Netlist From Connected Copper` 可能按所连焊盘命名，两个独立铜岛可能同名。先检查原始块。脚本拒绝 `.net` 的同名多块，避免掩盖断岛。CSV 若已把这些块展平，就无法恢复原始连通关系。此时应回读未展平数据，按每个物理连通块独立编号，列出全部端点，再对照意图检查分裂和误并。特殊 Net Tie、孤立焊盘、跨层孔壁和多重同号脚在板与 CAM 中单独复核。

参考 [Altium 原理图网表导出](https://www.altium.com/documentation/altium-designer/design-tools-interfacing#creating_a_netlist) 和 [PCB 连通性与网表管理](https://www.altium.com/documentation/altium-designer/pcb/understanding-connectivity#netlist_manager)。
