# 离线封装库与符号库

新项目先查 [zenghi/altium_lib](https://github.com/zenghi/altium_lib)。完整库和 SQLite 放在项目私有目录，不提交二进制、模型或内部复核记录。查库、同步与测量都不启动 AD。内置[独立封装表](../assets/knowledge/altium_lib.csv)和[集成库封装表](../assets/knowledge/altium_intlib.csv)共用[版本清单](../assets/knowledge/altium_index.json)。

## 一次建库，按变更同步

已有 SQLite 时，查询、统计及登记只需 Python 标准库。同步需要可选的 olefile 0.47，测量内嵌 STEP 还需要 CadQuery 及其 OCP 后端。使用可信的独立虚拟环境，缺模块时保留待核项，不自动安装。对首次获取的库，在 Skill 外准备本地副本。用 Git 检查实际来源、提交和本地修改，已有副本需要更新时先保留修改，再在干净副本按需快进。以下 PowerShell 示例适用于已准备好的库。

```powershell
$root = 'D:\PCB\altium_lib'
$db = 'D:\PCB\altium_lib.sqlite'
git -C $root remote get-url origin
git -C $root status --short
$rev = git -C $root rev-parse HEAD
python scripts/library_db.py sync $root $db --revision $rev
python scripts/library_db.py report $db
python scripts/library_db.py m1 $db D:/PCB/M1-review.csv
python scripts/library_db.py find $db RES_0603 --kind pcb --details
python scripts/library_db.py find $db Cap_Tan_1206 --kind sch --details
```

- 从 Skill 根目录调用。目录必须是受控库根，数据库放在根目录之外。工作树有改动时版本标签加本地修订，禁止把自改文件标成未改原版。版本标签由调用方提供。工具按文件 SHA-256 做增量同步，不联网、不修改源库。
- 每次重算文件摘要，内容相同的条目保留 ID 和人工结论，更新 revision。变动文件重建对应全部条目并重置为 pending。新旧文件缺失时默认停止，复核清单、备份缓存后才可显式使用 `--prune` 同步删除。换解析逻辑时用新数据库或备份后 `--rebuild`，后者会重置所有人工结论。保留最近一次完整缓存，个别流损坏时仍登记可解析部分和 issues。
- 标准输出为 JSON，find 每条命中一行，按完整名称或明确 MPN 字段精确检索，ASCII 忽略大小写。逐一核路径、IntLib 子库 member、SHA-256 与实际料号。退出 0 表示执行成功，1 表示查询没有候选或同步、统计存在读取问题，2 表示输入、依赖或数据库错误。report 的 issues 与对象 gaps 分开统计。零读取错误仍须检查 gaps。
- `pcb` 返回焊盘编号、局部坐标、原始顶中底层尺寸、孔径、角度和图层形状代码，单位 mm 与度。自定义叠层、异形铜、铣槽、掩膜和钢网另核。模型保留来源的 ID、层、角度及带单位偏移。只看 3D 实体记录，避免把其他图元残留文本误当模型。遇到 M1 先按[层对迁移](layers.md)在派生库核实，不能直接覆盖库或当作板框。
- `sch` 保留符号引脚编号、名称、分部件、显示模式、原始坐标和长度及封装链接。相同编号可能是不同显示模式，同一条目中的多处同号焊盘也不能盲删。原理图原始坐标仅用于查找和对比，不可与 PCB 的 mm 混用。仅有封装引用时不自动继承料号、方向或极性。
- 支持此批库中观察到的 CFB、IntLib 内嵌 PCBLib/SchLib 流与若干 AD 二进制记录。单个解压成员上限 256 MiB。版本变化、特殊编码、分数坐标扩展、参数别名、外链和未知记录可能缺失或解析不完整。不能用零命中直接判定缺件。需按[查库与方向流程](orientation.md)再核实来源、自有库及对应料号。

## M1 迁移清单

m1 读取 SQLite 并另建 UTF-8 CSV。每条命中封装一行，带文件、集成库成员、库摘要和模型名称。同名封装可能来自多个来源。检查的是 3D Body 的 V7_LAYER 标记，命中只说明有必要核对层用途，不会移动模型或修改库。按实际配对在派生库预演 M13/M14，核零度、首脚、极性、Z 高度、翻面和 M1 贴片图输出，确认无误后才迁移。未命中不代表模型完整或层号已验收。

## 实体几何与人工验收

以下变量取自上一步精确查询的同一条结果。先选定来源和版本，候选不唯一时逐项比对。measure 按模型出现次序从 1 编号，验证整个库摘要、读取唯一匹配的内嵌流，临时解压后计算原始 STEP 的包络。模型原点、轴向和安装姿态另核。

```powershell
python scripts/library_db.py measure $root $db $id --model 1
python scripts/library_db.py mark $db $id verified --mpn $mpn --sha256 $sha256 --evidence $record
```

mark 只登记当前条目最近一次受审料号的人工结论。状态有 pending 待核、verified 已验证、error 存在错误、fixed 已修复待复验、blocked 禁用。先完成手册、尺寸、极性及 1 脚、翻面和装配检查，才可以登记 verified。对比 reviewed_mpn、reviewed_revision 与 evidence 不同的对象必须重新复核。证据路径和复核真实性由项目负责，脚本不会代签。多料号、历史结论在项目复核表中分开保存。

## 两份离线索引

从 Skill 根目录执行。默认先列独立库，再列集成库。可按名称精确查找，也可查文件或成员路径。任一表缺失或两表的 SourceRev 不一致时应完整更新 Skill，避免混用不同版本。新版 Skill [随使用自动更新两表](updates.md)，实际库文件和个人 SQLite 另行同步。

```sh
python -B scripts/find_library.py RES_0603
python -B scripts/find_library.py SOP8 --exact --source integrated
python -B scripts/find_library.py PCB_Passive --source standalone
```

独立表沿用 LibraryPath、Footprint、ModelIDMarkers、SourceRev 四列，集成库表在 LibraryPath 后增加 Member。区分同一 IntLib 的不同内嵌 PCB 库，例如 `电源芯片.IntLib` 的 `PCBLib/0.pcblib` 和 `PCBLib/1.pcblib`。ModelIDMarkers 按 3D Body 的非空 MODELID 计数，不能据此判断模型可用性。原理图符号、详细几何及人工复核记录保留在本地数据库。

## GitHub 自动同步

[工作流](../.github/workflows/sync-library-index.yml)运行在 zenghi/altium_skill 的 main 分支。通过 Git 只读检查公开源库，不需要跨仓库密钥或运行 AD。

- 每小时第 17 分钟检查，调度可能延迟。只有源提交或索引摘要变化才下载。通过 [Actions](https://github.com/zenghi/altium_skill/actions/workflows/sync-library-index.yml) 的 Run workflow 选择 main 可立即请求完整重建。修改同步逻辑或索引文件并推送到 main 也会重建。
- 通过自测后只提交 altium_lib.csv、altium_intlib.csv 和 altium_index.json，内容无差异时不提交。发布前再次检查源版本。并发任务串行，不强推，推送遇到冲突时保留远端版本。失败可查看 Actions 日志，修正源库或同步脚本后再运行。
- 使用目标仓库的临时 GITHUB_TOKEN，只申请 contents 写入权限。源库需公开可读，目标仓库需允许 Actions 写入 main。GitHub 可能暂停长期无活动的公开仓库定时任务，可在 Actions 中重新启用。Actions 只更新 GitHub 仓库。本机下次使用 Skill 时再拉取已发布版本，不改个人 SQLite。

## 维护索引

仅维护者运行 [sync_library_index.py](../scripts/sync_library_index.py)。该命令会连接 GitHub，读取固定的公开源 `zenghi/altium_lib` 的 `main`，在临时目录构建同一提交的两表。使用独立 Python 环境安装 [锁定的依赖](../scripts/requirements-index.txt)。默认检查版本和两表摘要，相同则跳过下载。加 `--probe` 仅输出 current 或 changed，加 `--force` 可强制重建。源库版本中途变化、解析失败、重复键或任一表为空时停止发布。删除和改名通过全量重建同步。脚本不修改源库或个人数据库，不自行提交。

```sh
python -m pip install --only-binary=:all: --require-hashes --no-deps -r scripts/requirements-index.txt
python -B scripts/sync_library_index.py
python -B scripts/selftest.py
```

完全离线时，已核对本地数据库与实际 Git 提交一致的维护者可分别导出两份候选 CSV 到新文件。发布时三份文件必须同版，禁止仅替换其中一份。

```powershell
python scripts/library_db.py export-index $db D:/PCB/altium_lib-new.csv
python scripts/library_db.py export-index $db D:/PCB/altium_intlib-new.csv --integrated
```

## 历史迁移基线

以下为 PR #1 合并当时的检查结果。当前版本与数量以[索引清单](../assets/knowledge/altium_index.json)为准。

[altium_lib 提交 b76d1b5](https://github.com/zenghi/altium_lib/tree/b76d1b57d833b94b385e87554d1594b5d633676b) 共读取 88 份库文件。22 个独立 PcbLib 有 1,331 条封装记录，IntLib 内另有 1,663 条。合计 2,994 条封装、1,276 条符号、43,701 个焊盘、19,749 条引脚和 5,316 条 3D 实体记录。重复同步时 88 份文件均复用缓存。

[PR #1](https://github.com/zenghi/altium_lib/pull/1) 已将 1,499 条封装记录中的 3,664 个 M1 实体迁至 M13。合并后全库回读，M1 上有 0 个 3D 实体，M13 上有 5,196 个。其他层的 120 个实体保留原层。M1 上仍可能有非 3D 图元，贴片图需另核板框。RES_0603 的 RES0603.STEP 位于 M13，原始包络为 1.60 × 0.82 × 0.45 mm。查到候选后仍需核实模型链接、方向、极性及翻面。新建数据库的条目初始状态均为 pending。
