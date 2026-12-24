# InteractiveHtmlBomForAD 贴片图

先确认本机脚本来源、版本或提交、AD 完整版本、板号、修订、装配变体及贴片图范围。沿用项目已验证的版本。以下行为来自 `lianlian33/InteractiveHtmlBomForAD` 两个代码快照的静态核对。其他分支先用小板复测。仅凭 HTML 内的 `ibom_version = v2.3` 无法区分这两个快照。

**默认静默**。同修订、同变体、同配置的 HTML 可直接离线复用。需要重新导出时先核[低干扰入口](ad-bridge.md)。已核对的 c6a420df 版 main() 会尝试打开资源管理器。脚本工程副本可在本机验证 ExportQuietIBOM 后用于减少开窗。下文为传统入口和其输出行为，人工入口仅在确需交互时使用。

## 1. 先辨认插件，避免分错料

| 核对项 | 发布版 [v0.3.17](https://github.com/lianlian33/InteractiveHtmlBomForAD/releases/tag/v0.3.17) · `6d86c471` | [master 快照](https://github.com/lianlian33/InteractiveHtmlBomForAD/tree/c6a420dfae0229e606df986e10aa06465374e591) · `c6a420df` |
|---|---|---|
| `main()` 默认输出，例 `Ctrl.PcbDoc` | 板文件旁 `PnPout/Ctrl.html` | 板文件旁 `IBOMForAD_Out/Ctrl_IBOM.html` |
| Value | PCB 的 `Comment.Text` | 关联原理图的 `Value` 参数，另列 PCB Comment。读不到原理图时可缺 Value、Link 列 |
| 合并为一行的依据 | 位号首字符、封装 Pattern、PCB Comment | 位号首字符、Pattern、原理图 Value、PCB Comment、`ComponentLink1Description` 和 `ComponentLink1URL` |
| 勾选 `BlacklistEmpty` 时排除 | Comment 恰为 `DNP`、`~` 或空串 | Comment 恰为 `DNP` 或 `~`，空串仍保留 |
| 无配置首次运行 | `startWin()` 默认排除 TH，`main()` 默认保留 TH | 两入口默认保留 TH |

两版均直接拼接分组字段，无分隔符，不自动用 MPN 区分。将 Comment 做成可识别的装配标识，单独维护 Value、制造商、完整 MPN 和内部料号。例如同为英制 0603 的两颗 100 nF 选用不同耐压，可用 `100nF 16V X7R [CAP012]` 与 `100nF 50V X7R [CAP018]` 这类格式区分（料号仅示意）。同组逐位号回查批准 BOM。若同组混进两种不可互换的料，先修正映射并重导。

## 2. 在 Windows 与 AD 中导出

1. 已安装可用则直接复用。首次从可信上游取完整目录，检查批处理和脚本内容，解压到本机可写的固定路径，运行一次 `Initialize.bat`。它写入绝对路径 `rootPath.js` 并拼接 `dist/InteractiveHtmlBomForAD.js`。移动目录或更新源码后重新初始化，检查生成文件非空。不要用 Node.js 代跑 AD 脚本。
2. 在 AD 打开 `InteractiveHtmlBomForAD.PrjScr` 和目标 PCB 工程，完成校验、ECO、保存。激活正确的 `.PcbDoc`，确保关联原理图可读。通过 **File → Run Script** 选 `startWin()` 设置并生成，或选 `main()` 按配置直接生成。两入口的显示默认值可能不同。记录实际入口和插件根目录 `config.ini`，保留设置截图。
3. 建议首轮启用双面、焊盘、丝印，显示角度置零。首次对账关闭全部排除项，核对全板后再设生产范围。按需加网络、走线和过孔，导出时间和文件体积会增加，对外分发前检查网络名及链接。旧版不要预设网络高亮可用。
4. 两版 `main()` 均把文件名截到第一个点，同名输出会被覆盖。例 `Ctrl.A.PcbDoc` 和 `Ctrl.B.PcbDoc` 会相撞。每次导出先检查目标，再及时按 `板号_修订_变体_范围_iBOM.html` 独立归档，登记对应 BOM、坐标和装配图版本。网页勾选状态只作工位辅助，换批次先核实已清空。

AD [脚本文档](https://www.altium.com/documentation/altium-designer/scripting)说明可打开运行现有 JScript。`Legacy.Scripts.SupportOldLanguages` 在该段针对新建 VBScript，无需为本流程例行修改。实际可用性仍取决于脚本版本、AD API 及 Windows 的 ActiveX 环境。先在工程副本上验证。没有运行环境时将导出和网页验收记为待验证。

## 3. 板框、丝印与方向

- 新板默认遵循[机械层 1 的板框与挖孔约定](mechanical.md)。首次用 `startWin()` 在 **General → Pcb outline layer → Mechanical 1** 选择机械 1 层，生成后复核插件根目录 `config.ini` 的 `[General]` 下为 `PcbOutlineMech1=1`。两版缺省或为 0 时可能读取 Keep Out Layer。选项按实际层号识别，改层名无法替代选层。
- 两版只从选中层收集 Track 与 Arc，Board Shape 只提供包围框。原生 Board Cutout 不会自动变成 HTML 的边线。由板形生成线弧时开启 **Include Cutouts**，关闭 **Route Tool Outline**。逐个对照外形、缺口、内环和圆角。孔槽另核钻铣文件。已有项目若 M1 被占用，保留原用途，在导出副本处理，勿为显示板框给正式工程增加禁布限制。
- 代码依据见[发布版边线提取](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/v0.3.17/ecad/AD10.js#L546-L603)、[新版边线提取](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/ecad/AD10.js#L600-L657) 和[界面设置](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/dist/mainWin.js#L182-L186)。
- 两版解析 Top/Bottom Overlay，`fabrication.F/B` 输出为空。重要极性和方向要有清晰可读的丝印并配套正式装配图。检查自定义焊盘、异形孔、上下形状不同的焊盘及中文字符。与 AD/CAM 不一致时不以 HTML 判定加工尺寸。
- `F` 为顶面，`B` 为底面。网页底面已有水平镜像。用不对称缺口、连接器方向和底面 IC 的 1 脚交叉验证，勿额外镜像坐标。高亮逻辑为 `"A1".indexOf(焊盘名)`，连名为 `A` 的焊盘也可能高亮。以器件手册、引脚映射、实物标志和装配图核对 K/A、正负极、1 脚与插合面。

测试点和通孔信号排针按[功能丝印核对](silkscreen.md)另查。可运行 `python scripts/check_silkscreen.py --html "<贴片图>"` 读取已导出的文字。HTML 中有同名文字仍须确认对应的是哪一针，以及最终印刷和装后可见性。

## 4. 按变体对账

1. 以该变体批准的装配 BOM 建立实装、DNP、手焊、非贴装对象清单，注明每个例外的理由。两版过滤逻辑都未直接按 AD 的 Not Fitted 或自定义 DNP 字段筛选。仅切换变体或改 HTML 文件名不会自动得到匹配的贴片图。
2. 单焊盘过滤会排除焊盘数 ≤1 的对象。带任一 Multi-Layer 焊盘的混合连接器也可能被判 TH。单焊盘弹片、屏蔽件、固定脚连接器逐个核对。若过滤规则无法表达变体，用隔离的导出副本按已核清单调整 Comment 和过滤，另核替代料与封装。保留差异记录，勿回写主工程。仍有歧义时只作全板定位参考，随附该变体的正式装配图及禁装清单。
3. 用最终 HTML 的明细核对位号集合与实装范围，分别对比顶面、底面，核对每组数量、物料、封装。确认 DNP 未进入待贴行，板上仍显示其焊盘属正常。机贴坐标仅同机贴子集相等，记录手焊等差异。任一漏件、重复、错面、混料或反向都要处理后重导。
4. `exportJSON()` 另存同一默认目录下的 `Ctrl.json`。顶层 `components` 是过滤前的元件，`ref/footprint/layer/val` 含义见上表，新快照另有 `comment`。不可把 `pcbdata.footprints` 末尾空位号的自由焊盘容器算作元件。HTML 内实际分组在解压后的 `bom.both/F/B`，每行第 4 项是位号与索引对，`bom.skipped` 是被过滤索引。只核过 JSON 仍需核 HTML。
5. 两版的 `exportBOM()` 和 `exportPnP()` 都可能把已过滤的多焊盘件追加到表尾，缺独立禁装标志。脚本 PnP 的中心取包围框中心，未必等于吸取点。生产文件单独从已核变体的 AD 输出生成，并与贴片厂确认原点、单位、吸取中心和底面旋转。

**最小试板**可用顶面 U1、底面 D1、含固定通孔的 J1、同封装不同料的 C1/C2、禁装 R9。假设仅 D1 在底面、J1 手焊、R9 的导出 Comment 为 `DNP`。启用 `BlacklistEmpty`、关闭 TH 排除，其他实装件均有正常 Comment。全实装图应有顶面 4、底面 1，C1/C2 分行，R9 不在待贴行。机贴清单应有 4 件。逐项搜索高亮，翻看底面并离线重新打开。记录实际结果和截图。

## 5. 快速排障与核对来源

- 无入口或空白页先查初始化产物、目录权限、活动板、模板是否完整。缺 Value 查聚焦工程和原理图链接。缺单面先查过滤、图层可见性和异常字符，必要时在副本对比已合并的 [PR 21](https://github.com/lianlian33/InteractiveHtmlBomForAD/pull/21)。遇到导出崩溃可参考 [PR 22](https://github.com/lianlian33/InteractiveHtmlBomForAD/pull/22) 的编码排查，不将提案当作已发布修复。
- [AD 运行脚本](https://www.altium.com/documentation/altium-designer/scripting/running-scripts) · [AD 板框操作](https://www.altium.com/documentation/altium-designer/pcb/defining-board-shape) · [上游安装说明](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/README.md)
- [发布版解析](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/v0.3.17/ecad/AD10.js) · [发布版过滤](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/v0.3.17/core/ibom.js) · [新版解析](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/ecad/AD10.js) · [新版过滤](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/core/ibom.js) · [导出函数](https://github.com/lianlian33/InteractiveHtmlBomForAD/blob/c6a420dfae0229e606df986e10aa06465374e591/tools/inPcb.js)
