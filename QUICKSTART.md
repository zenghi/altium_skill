# Altium PCB 中文 Skill 3.1 · 开工指南

用于 Codex，配合你已有的 Altium Designer 和 InteractiveHtmlBomForAD。可以从一句板卡需求、一个元件手册、一套已有工程或一份贴片图开始。

## 安装或升级

1. Windows 先确认已有 Python 3.9+。把安装包或 [GitHub 源码 ZIP](https://github.com/zenghi/altium_skill/archive/refs/heads/main.zip) 解压到下载目录，进入含 `SKILL.md` 的那一层，双击 **install-windows.cmd**。不要在压缩包内直接运行。带版本清单的安装包可离线首次安装，源码 ZIP 安装时需联网。
2. 默认安装至 `%USERPROFILE%\.agents\skills\altium-pcb`。只有旧式 `.codex\skills\altium-pcb` 时原位处理。已有未修改的旧安装包可直接升级。提示 `local` 会保留现场，先把原文件夹完整移到技能目录以外备份，再安装并单独保留个人资料。只保留一份生效的安装。
3. 新开 Codex 会话，输入 `$altium-pcb`。未发现时重启客户端。首次装好后，每次使用前由 Skill 指示 Codex [静默检查 GitHub](references/updates.md)。历史版本需要先升级一次。参见 [Codex 官方安装位置](https://developers.openai.com/codex/skills/)。

按工程安装时，在**解压后的目录**用以下命令指向原安装目录，跳过全局安装。

```powershell
.\install-windows.cmd --target "D:\PCB\采集板\.agents\skills\altium-pcb"
```

其他系统可用 `python3 -I -B scripts/update_skill.py --install`。也可以直接用 Git 安装到空目录。已从官方仓库克隆的旧版先在干净的 main 分支运行一次 `git pull --ff-only origin main`。

```sh
git clone https://github.com/zenghi/altium_skill.git "$HOME/.agents/skills/altium-pcb"
```

## 在已有 AD 会话试用 MCP

已部署可信工具时优先试 [eda-agent](references/eda-agent.md)。也可用 [altium-mcp](references/altium-mcp.md) 做局部修改。先从只读检查开始，按[副本流程](references/ad-bridge.md)选择一个服务。

> $altium-pcb 只读检查当前工程副本。如果已有 eda-agent 桥接，先确认版本、活动板完整路径和未保存状态。比对 U3 供电和地的原理图端点与 PCB 焊盘，再量去耦回路和出线首段。不要保存、运行 DRC 或拉起 AD，缺项就标为待核。

> $altium-pcb 用已有 altium-mcp 在指定工作副本预演 LED_EN 的顶层走线。只用 dry_run=true，列出每段线宽、盘外直出长度、绕行和失败原因。不写铜、不变更规则。

## 默认不开 AD

> $altium-pcb 静默检查当前板，先复用同版快照和已保存的文件。核芯片首段、正负极、1 脚和电源回流。在同网实铜的边界和换层处补地孔建议，避开天线和隔离带。给双面图、改前改后差异和待验证项。需要原生操作时集中使用已有 AD 工作副本。

从 Skill 根目录试用合成板，不需要 AD。输出目录必须为新目录。

```powershell
py -3 -X utf8 -B scripts/quiet_board.py assets/quiet/example/demo.snapshot ../demo-check --intent assets/quiet/example/intent.json --quiet
```

看 [读板和候选](references/quiet.md)、[库缓存](references/library-db.md)、[工艺和加密地孔](references/fabrication.md)、[本机试用入口](references/ad-bridge.md)及[交付核验](references/release-check.md)。已有数据库可直接查，首次同步和读二进制需 olefile 0.47，STEP 几何实测需 CadQuery/OCP。仅有磁盘文档时先确认实际保存的修订。

## 直接复制到 Codex

**从头做板**　把下例换成自己的参数。没有定下来的内容可留空。

> $altium-pcb 帮我开工做一块 24 V 输入、5 V 1 A 输出的控制板，带 RS-485、调试口和状态灯，板框 60 × 40 mm。先检查当前目录，在新目录 Control 建立 Rev A 资料。先算电源，列保护方案、连接器针表、核心料号和待核项，给出原理图分图、首个电路单元、层叠方案与布局顺序。最终用 InteractiveHtmlBomForAD 做双面贴片图。

**原理图专项**　可从厂家手册、原理图 PDF、原生工程或网表开始。

> $altium-pcb 按评审模式检查这份原理图，先查供电和复位，再查电压域、启动绑带、I²C 上拉、ADC 采样和选装变体。逐项给图页、位号、脚号、最坏值、出处和复测办法。把我给的预期端点和实际 .Net 对比。

**整板布局**　可提供板框、结构图、STEP、网表、器件封装及固定件要求。资料不全时先做分区。

> $altium-pcb 给这块带 USB、采样前端和无线模组的板做布局。把连接器、孔、天线窗口和外壳位置定下来，比较主控朝向，逐脚摆去耦，检查模拟区的热源和回流。给我一张有基准的顶底面布局草图和最难通道的试布记录。改动后查固定坐标和探针可达性。

**布线和丝印复核**　可提供走线端点与焊盘数据、顶底面丝印和阻焊、网表与排针针表。只有截图时先给局部建议。

> $altium-pcb 把关键走线整理到最短可行路径。普通芯片焊盘先居中等宽直出，盘外至少 0.20 mm，优先 0.30 mm，电源优先等宽引出。检查多余折角、偏移和缩颈，普通通孔最低孔径 0.30 mm、外径 0.50 mm，按电流比较并孔和加大孔径。逐点检查测试点、调试过孔和排针功能丝印，列出漏标、错针、装后遮挡及复测依据。

**电源芯片与走线**　提供芯片完整型号及后缀、工作电压、持续与峰值负载和板厂叠层。有板子时附局部铜层及相邻参考层。

> $altium-pcb 复核 TPS62160 DSG 的 12 V 转 3.3 V 电路。按照原厂引脚和参考布局，先画高侧和低侧两态，告诉我 C1 方向、地回程、SW、电感、VOS 和 FB 分别怎么摆怎么走。再核压降、启动、尖峰与散热。缺图的项目标待核。

**天线与射频**　优先提供完整料号、天线位置、板框、层叠和外壳结构。已有 VNA 数据时附原始 .s1p 与校准说明。

> $altium-pcb 做一块 ESP32-S3 无线采集板，USB-C 供电，带 I²C 传感器。先比较自带 PCB 天线和外接天线模组。给出原理图、分层净空、壳内电池与螺钉的限制、装机测试计划。只有主板确实有射频馈线时才求阻抗与线宽。

**板框与挖孔**　新板默认用 Mechanical 1 作为轮廓层。可提供受控的板图、DXF 或结构 STEP。

> $altium-pcb 将板框和贯穿挖孔轮廓放在 Mechanical 1，核实 Board Shape、Board Cutout 和钻孔文件。导出 InteractiveHtmlBomForAD 时选机械 1 层，对照外形、内孔、缺口及最终 CAM。

**层表和阻容感**　封装和模型按[自有库与方向检查](references/orientation.md)处理。原文件用于读取实际模型。

> $altium-pcb 按层表统一板和库，板尺寸放 M2，封装尺寸放 M21/M22。所有封装及 3D 先用 zenghi/altium_lib，缺项才外查，核正负极和 1 脚。按料号检查模型尺寸、焊盘与翻面，单列异常，保留旧库。

**建库**　把手册、已有 STEP 和目标库放在工作区。每个有实体的封装至少配一个简化模型。

> $altium-pcb 根据这份手册和模型建库。先核对完整料号与封装后缀，给出 SchLib 引脚、Pin Map、PcbLib 焊盘坐标和孔槽参数、阻焊与钢网方案、1 脚标记、吸取原点和 STEP 对齐步骤。无 STEP 时按图纸尺寸生成简化包络或在 AD 建立分块 3D Body，逐封装核对后列出待实测尺寸。

**投板前检查**　可先只提供 HTML。拿到批准的装配基准、实装 BOM 与坐标后再做交叉核对。

> $altium-pcb 审查当前目录 Rev B 的量产变体。读取 InteractiveHtmlBomForAD 导出的 HTML，核对顶底面、漏件、DNP、手焊、混料和坐标。按严重度给出位号、影响、改法与复测证据，未验证项单列。

## 可直接运行的工具

以下从 Skill 目录运行。Codex 可替你执行，无需手动建立表格。Windows 示例使用 Python 启动器，其他系统可把 `py -3 -X utf8` 换成 `python3`。

```powershell
py -3 -X utf8 scripts/new_project.py "D:\PCB\RadioBoard" --rev A --variant Base --topics "power,mcu,usb,bus,rf"
py -3 -X utf8 scripts/plan_review.py --topics "power,mcu,usb,bus,rf"
py -3 -X utf8 scripts/check_layers.py assets/layers/example/board.csv
py -3 -X utf8 scripts/check_layers.py assets/layers/example/library.csv --library
py -3 -X utf8 scripts/find_library.py RES_0603
py -3 -X utf8 scripts/find_library.py SOP8 --source integrated --exact
py -3 -X utf8 scripts/check_models.py assets/models/example/parts.csv assets/models/example/models.csv --rlc assets/models/example/rlc.csv
py -3 -X utf8 scripts/check_nets.py assets/nets/expected.csv assets/nets/actual.net
py -3 -X utf8 scripts/check_placement.py assets/placement/example/constraints.csv assets/placement/example/actual.csv
py -3 -X utf8 scripts/check_routing.py assets/routing/example/pads.csv assets/routing/example/tracks.csv
py -3 -X utf8 scripts/check_feed.py assets/rf/example/feed_points.csv assets/rf/example/feed_tracks.csv
py -3 -X utf8 scripts/via_calc.py --span-mm 1.6 --plating-um 20 --temp-c 80 --current-a 3 --via 0.30 1 --via 0.30 2 --via 0.40 1
py -3 -X utf8 scripts/check_silkscreen.py assets/silkscreen/example/expected.csv assets/silkscreen/example/actual.csv
py -3 -X utf8 scripts/check_silkscreen.py --html assets/silkscreen/example/demo.html
py -3 -X utf8 scripts/check_power_path.py assets/power/example/path.csv --current-a 2 --copper-c 85 --budget-mv 40
py -3 -X utf8 scripts/check_keepout.py assets/clearance/good
py -3 -X utf8 scripts/check_s11.py assets/rf/demo.s1p --band-mhz 2400 2500 --limit-db -10 --max-step-mhz 25
```

第一条会在指定位置建立新目录，已存在则拒绝覆盖。第二条只读显示组合检查清单。find_library 默认读取[同版](assets/knowledge/altium_index.json)的独立和集成封装索引，--source 可选 standalone、integrated 或 all，其余示例使用合成数据。压降示例故意超标，预期往返 44.53 mV，返回 1。开工时按实际任务选择 `power` 电源、`mcu` 主控、`usb`、`bus` 总线、`analog` 模拟、`rf` 天线射频、`emc` 干扰、`highspeed` 高速及 `safety` 安规。通用项自动加入，`all` 选全部 117 项。默认含 67 项通用检查、制造复核与交付清单及机械层目标表、板与封装库清点表、板框孔槽、阻容感标准登记、3D 登记、布局、坐标、布线、过孔和丝印表。含 power 时加入换流和压降表，含 rf 时加入净空和射频记录表。示例数据单独保存。

| 要解决的问题 | 读哪份说明 |
|---|---|
| 如何用 Mechanical 1 保存外形和挖孔 | [机械层约定](references/mechanical.md) · [插件板框选项](references/ibom.md) |
| 机械层怎么配对、尺寸和装配图怎么出 | [M1 至 M34 层表与迁移](references/layers.md) |
| 电阻、电容、电感哪些 3D 可以优先用 | [阻容感登记与历史三库](references/rlc.md) |
| 如何检查封装漏模和生成简化 STEP | [封装建模](references/library.md) · [3D 登记及生成示例](references/models.md) |
| 如何画图、选外围件、审电路 | [原理图设计](references/schematic.md) · [分电路实例](references/circuits.md) · [电气计算](references/calculations.md) |
| 如何查端点接错、走线修改丢支路 | [网表比较](references/netcheck.md) · [AD 改板流程](references/ad-review.md) |
| 如何摆元件、试密脚扇出、检查固定坐标 | [整板布局](references/placement.md) · [坐标与去耦](references/placement-check.md) |
| 如何居中直出、比较线长、核对过孔 | [布线与转角](references/routing.md) · [并孔和增径](references/power-vias.md) |
| 测试点、调试孔和排针有无功能标注 | [逐针丝印核查](references/silkscreen.md) |
| 电源芯片摆放与走线怎么核对 | [五款原厂实例](references/power-layout.md) · [供电回程与窄颈定位](references/power-path.md) |
| 如何定天线位置、各层和壳内净空 | [天线类型与 AD 操作](references/antenna.md) · [坐标与立体包络检查](references/keepout.md) |
| 如何初算线宽、选匹配元件、读 VNA 文件 | [射频与 L 型匹配](references/rf.md) · [S11 复核](references/s11.md) |
| 外部 Skill 如何整合 | [八个仓库及采用范围](references/sources.md) |

## 第一次运行的预期

新板会有 `START.md`、`AD/`、`Library/`、`Review/`、`Outputs/`。设计依据、逐脚记录与变体清单放在 Review。正式图纸和导出按修订及变体区分。先看 [开工模板](assets/project/START.md)、[封装与 3D](references/library.md)、[贴片图操作](references/ibom.md) 和 [装配对账](references/assembly.md)。

在能运行 Python 3.9+ 的机器上，基础检查无需第三方依赖。手动自测可在 Skill 目录执行 `py -3 -X utf8 -B scripts/selftest.py`。内附两个版本的合成样本和故障测试，不包含真实生产资料或第三方插件。

**能力边界**　这是 Codex 工作流和检查工具。AD 原生编辑、运行插件、ERC、DRC 及 3D 实机验证需要相应的 Windows AD 环境与可用操作权限。未连接时仍能完成设计计算、工程资料、可执行操作步骤以及已有导出物的核对。交互贴片图用于辅助装配，生产放行要回到同版源工程、正式输出和实际复核证据。
