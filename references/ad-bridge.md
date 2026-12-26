# 选择 AD 桥接并验证工作副本

只查已有快照、库、BOM 或设计方案时走[离线流程](quiet.md)。需要实际操作 AD 时先核实用户指定的服务、已有 Windows 会话和副本路径。先查工具清单及参数，不根据名称猜测能力。

| 可用环境 | 第一项操作 | 允许继续的依据 |
|---|---|---|
| [eda-agent](eda-agent.md) · 两者都可用时优先 | `app_get_report` 后用 `app_context` 核路径 | 脚本与服务匹配，工作副本和活动文档一致，已知未保存状态 |
| [altium-mcp](altium-mcp.md) | `get_server_status`，另在系统确认 AD 已运行 | 已核实实际程序与文档，允许原生操作。仅查路径不足以证明已连接 |
| 现有 QuietPCB 脚本 | 从目标工作副本生成本轮快照 | 已核实路径、修订、来源和完成标志。只允许下文列出的操作 |

1. **基线**。备份工程、库和输出配置，隔离引用路径。记录活动文档、板号、修订、变体、面别、原点、单位、工具版本和修改前网表。用已知焊盘校准坐标，mil 与 mm 的换算为 1 mil = 0.0254 mm。
2. **预演**。原理图逐针核对并验证 ERC 和 ECO。布线先限定普通网络试算，核首段、回流、铜间距、净空和规则，不允许为提高布通率放松约束。工具无预演接口时先离线写出预期差异。一次只用一个服务，一批只改一类对象。
3. **写入与回读**。仅在任务已授权修改的副本应用审过的动作。逐项复读位置、首脚、网络、3D 和走线，对比预期。异常、超时、焦点切换或部分成功后停止写入，保留日志，先复核实际状态。禁止换另一服务重试同批写入。
4. **放行**。重铺并核实铜、未布线、完整 DRC 报告及豁免。检查本轮制造文件与变体，仍用 [InteractiveHtmlBomForAD](ibom.md) 出贴片图并[对账](assembly.md)。未运行的检查标记待验证。只保存已获准的副本，不代关其他工程。

## QuietPCB · 用已有 Altium 会话批量提取和复核

优先使用已有的同版快照、导出物或离线读取器。仅在原生回读、辅助改板或调用本机生成容器时进入 AD。所有动作在一个会话内完成。桥接脚本不启动进程、不抢占另一个实例、不切换文档、不自动保存或关闭工程。脚本本身不弹窗，AD 的许可、脚本信任、编译错误及输出器仍可能请求交互。遇到阻塞保留现场，禁止模拟按键盲点确认。

**验证范围**　[原生脚本](../native/QuietPCB.pas)是供本机试用的 DelphiScript，随包测试只核对代码约束及文件协议，未在 Windows AD 编译或实板运行。先用已备份的小样板验证每个入口，尤其是当前 Build 的 BoardOutline、规则、图元接口和输出进程。不得因存在成功标记直接放行。无法运行时继续离线工作，报告未验证项目。

## 1. 在一次会话内只读采集

1. 在已有 Windows AD 中按安装版的 Run Script 对话框浏览 [QuietPCB.PrjScr](../native/QuietPCB.PrjScr)，保持同目录的 QuietPCB.pas。也可在该版本支持时安装成本机脚本快捷命令。只使用审阅过的工程副本，将已保存并处于 PCB 编辑器焦点的目标板作为当前文件。要试改时预先准备单独目录中的 `板号.work.PcbDoc`，打开这份副本后再采集。
2. 从当前 PCB 编辑器运行 `ExportSnapshot` 一次。不能从脚本源代码编辑器当作活动文档运行。对 `A.work.PcbDoc`，输出目录为同级 `A.work.PcbDoc.snapshot`。已有该目录、目标尚未存盘、焦点不一致时静默退出。重采前将旧目录整体归档，用新的空位置。不要以旧标志判断本轮已完成。
3. 核对 `metadata.csv` 的文件名、SnapshotId、Source=AD 以及最后生成的 `COMPLETE.txt` 单行 ADSNAP1。可控异常会写 ERROR.txt。缺完成标记时禁止使用半成品。保留快照原样，将分析结果另存。
4. 批量跑离线工具，集中复核差异。仅需定位时，在快照目录新建 `locate.txt`，用单行 ASCII 写唯一位号，如 U3，运行 `LocateRef`。该命令追加选择并缩放，会影响视图和选择集，不改布线。只看一个元件时事先清除旧选择。

### 快照边界

CSV 的数值使用小数点。AD 绝对坐标单位 mm，保留原生角度，原点坐标另列。顶层 F、底层 B、多层 M，内层读取层名。文本中的非 ASCII、控制字符与反斜杠按 UTF-16 码元编码为反斜杠加 u 和四位十六进制数字，避免 Windows 区域设置损坏网络名。下游按 [board_data.py](../scripts/board_data.py) 解析。只有 Source=AD 的原生导出可用于回写。快照内的 ID 是行号，不是跨修订稳定的 UID。

| 文件 | 内容和边界 |
|---|---|
| components、pads | 位号、封装、放置原点、层面、原始旋转、可移动标志，焊盘编号、中心、面尺寸和孔径。多层盘只取顶层尺寸，异形、槽孔和复杂焊盘堆叠另查 |
| tracks、arcs、vias、nets | 信号层独立线弧、过孔、网络。排除元件图形和铺铜生成的线弧，不能推导完整连通性。过孔使用名义直径，逐层焊环仍需回读 |
| outline、contours | BoardOutline 返回的几何多边形。最大面积环单列，全部返回轮廓另存。弧边离散化，开窗、刚柔区等可能不完整，不能替代真实 CAM、M1 或铣削资料 |
| polygons、rules | 铺铜包围框、网络和层，传统规则的名称、类别和作用域。不能据此断言实铜连接、阻抗、叠层、孔壁或约束管理器规则已验证 |

## 2. 可选的工作副本编辑

先在离线差异图上复核动作。确认芯片及连接器方向、实际回流、避让、元件全外形、孔到铜距离、阻焊、盘中孔、禁布及板边余量。只在受控工作副本上显式执行 `ApplyPlan`。该入口仅处理同一快照目录下的 `plan.tsv`，首行字段为 ADPLAN1 和原生 SnapshotId，其余 1 至 500 行为以下动作。文件使用无 BOM ASCII，字段间为一个真实 Tab，不加引号或列标题。数值用十进制点号及绝对 mm。以下用空格展示字段顺序。

```text
ADPLAN1 SnapshotId
MOVE Ref Side OldX OldY OldRotation NewX NewY
TRACK Net Layer OldX1 OldY1 OldX2 OldY2 Width NewX1 NewY1 NewX2 NewY2
VIA GND X Y Hole Diameter
```

- MOVE 平移顶底面未锁元件，保留面别和角度。不会拖动附属布线，已布线元件需另审必要的断接和重布。
- TRACK 调整已有顶底面直线两端，保留原宽、网及层。原有端点方向必须精确匹配，不新增、不删除轨迹。不可用于需联动的差分、调长、受控射频等走线。
- VIA 添加普通 GND 通孔，要求直径至少 0.50 mm、孔径至少 0.30 mm、单边名义孔环至少 0.10 mm。只作中心在板内和现有孔、新孔之间的名义外径重叠预筛。实际净距、同网实铜、板边挖空、天线及隔离带、钻孔工艺必须独立核对。

写入前重新采集并比较每张快照表，核位号或原始几何、可移动状态、重复目标和目标坐标。任一动作预检失败时整批拒绝。进入编辑前写一次性 `apply.lock`，不会自动重试。检查 `apply-status.txt`。

| 结果 | 后续动作 |
|---|---|
| REJECTED、REJECTED_LINE_n、STALE_SNAPSHOT | 不强行重试，先核任务格式、活动文档、当前快照和差异 |
| PARTIAL_POSSIBLE_DISCARD_WORK_COPY 或异常、仅有锁无结果 | 编辑阶段可能部分完成，关闭该隔离副本且不保存，重新从受控来源建立副本。不要依赖自动回滚 |
| IN_MEMORY_ONLY_REPOUR_DRC_REQUIRED | 仅在内存执行，仍需重铺、核实每个孔两端实铜和铜颈、网络连通、飞线、未布线、批量 DRC 与更新后结构。复查无误再另存新修订并重新导出快照确认 |

快照比较不能检测到快照范围外的全部变化。对当前文件和目录只允许一个操作者。没有结果标记时按未完成处理。

## 3. 可选的本机 OutJob

仅对已经在本机测试过的、隔离的文件输出容器使用。先验证该副本关联到正确项目、源板、修订和变体，所有已启用输出指向**全新且为空的本地目录**，不含外部程序、打印、脚本、上传、发布或共享目录。该命令使用 OutJob 中已启用的 Generate 输出设置，不能在命令中强制选择单一容器或重定向目的地。无法确认这些条件时不调用。

将当前已存盘的焦点 OutJob 副本命名为 `A.work.OutJob`。同目录 `A.work.OutJob.allow-local` 内容为单行 `LOCAL_GENERATE_ONLY`，在已有 AD 中显式执行独立入口 `GenerateLocalOutJob`。脚本先写同名后缀 `.requested` 防重复调用，再提交旧式 WorkspaceManager OutputBatch 请求。这个标志只表示尝试请求，须回读文件并核文件时间、变体、CAM、钻铣、BOM 和贴片坐标。若宿主版本不支持，沿用本机已验证的 Generate 命令。单独运行[交互贴片图插件](ibom.md)，不得在一个仍在执行的脚本中嵌套运行其他脚本。

接口和适用性参考 Altium [脚本系统](https://www.altium.com/documentation/altium-designer/scripting)、[运行脚本](https://www.altium.com/documentation/altium-designer/scripting/running-scripts)、[脚本对象](https://www.altium.com/documentation/altium-designer/script-api-objects) 及[公开的脚本实例](https://github.com/Altium-Designer-addons/scripts-libraries/tree/b491876499766563ac0cdd49b3a205e8bae3a753)，包括 QuickSilk、StitchingVias 和 XIA Release Manager。接口和命令行为以目标 Build 的实际测试为准。

## 4. 已部署 InteractiveHtmlBomForAD 时减少窗口

已检查上游 [c6a420df 的 main()](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/core/ibom.js#L375) 会在输出后直接尝试打开资源管理器。[mainWin.js 的打开选项](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/dist/mainWin.js#L245) 控制窗口入口，不能假定 main() 也遵守。若已具备同版 HTML，直接离线核对，不重复导出。

- 已部署且已初始化该版插件时，用其 PrjScr 的受控副本，确认引用现有 `dist/InteractiveHtmlBomForAD.js` 和正确的可信 web 目录。将 [QuietIBOM.js](../native/QuietIBOM.js) 作为另一份 JScript 文件加到该脚本工程副本，保留原插件和配置。若当前 Build 不支持跨单元访问这些函数，在单独的本地测试工程里把此入口追加到初始化后的 JScript 文件副本末尾，仅引用该合并副本一次。无需另开 AD，也无需修改用户的正式安装。
- 确认 `config.ini` 的 General 中 `PcbOutlineMech1=1`，核准装配变体和过滤项。保存并激活本地 PCB，确保其他脚本已结束，单独运行 `ExportQuietIBOM`。它复用插件的 getConfig、parsePcb、generateBom、generateFile，沿用原配置，要求有效 M1 边界，输出到 `<完整板文件名含扩展名>.quiet-ibom.html`。目标已存在时跳过，另存上一批后再运行。仅接受本地盘符路径，请确认盘符未映射到网络。
- 该入口不调用主窗口、浏览器或资源管理器。JScript、ActiveX、插件内部异常或 AD 安全提示仍可能需要交互。接口不兼容或权限不足时可能无产物，按失败处理并保留现有文件。使用其他版本时核实 API 与导出内容后再接入。没有对应运行环境时仅做离线校验。
- 记录运行前文件不存在，运行后检查生成时间、文件大小和下列逐位号对账，再检查双面、M1、孔洞及方向。无独立清单时用 `--html 文件 --list` 仅盘点。

```sh
python scripts/check_assembly.py assembly.csv --html "A.work.PcbDoc.quiet-ibom.html" --bom bom.csv --pnp pnp.csv --list
```

原生方法交叉核查可参阅 [元件平移](https://github.com/Altium-Designer-addons/scripts-libraries/blob/b491876499766563ac0cdd49b3a205e8bae3a753/Scripts%20-%20PCB/FlipComponents/FlipComponents.pas#L184)、[板形轮廓](https://github.com/Altium-Designer-addons/scripts-libraries/blob/b491876499766563ac0cdd49b3a205e8bae3a753/Scripts%20-%20PCB/QuickSilk/QuickSilk.pas#L1363)、[弧中心和线宽](https://github.com/Altium-Designer-addons/scripts-libraries/blob/b491876499766563ac0cdd49b3a205e8bae3a753/Scripts%20-%20Outputs/Hyperlynx%20Exporter/Hyperlynx_Exporter.pas#L587)及 [OutputBatch 的 Generate 请求](https://github.com/Altium-Designer-addons/scripts-libraries/blob/b491876499766563ac0cdd49b3a205e8bae3a753/Scripts%20-%20Examples/XIA_Release_Manager/XIA_Release_Manager.pas#L3178)。这些旧示例仅佐证 API 用法，不能保证目标版本可运行。
