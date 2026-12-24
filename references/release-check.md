# 本地交付核验

在实际文件导出结束、工程修订与装配变体确定后运行。工具不会打开或操作 AD，不触发 OutJob、插件、打印或上传。不要在输出仍在写入时执行。若只有快照或模拟资料，保留待验证。工具不会作出生产放行结论。

## 准备独立的预期清单

1. 按 [原生桥接和 OutJob](ad-bridge.md) 或本机既有流程，在对应变体的新空输出目录生成文件。用 [InteractiveHtmlBomForAD](ibom.md) 导出正式 HTML。使用项目骨架的 `Review/A/Base/assembly.csv` 填写独立装配基准，按[装配对账](assembly.md)准备同版 BOM 和 mm 单位的贴片坐标。禁止从实际输出反填预期表。
2. 新项目已生成 manifest.csv，旧项目按需复制[清单模板](../assets/release/manifest.csv)到对应变体的 Review 目录。以最终 OutJob 配置和计划交付内容列出所有预期文件，每个文件一行。清单由使用者或流程提供，工具不解析 OutJob 原生配置。未能确认内容范围时不要用目录遍历结果当作预期。
3. 对照当前检查清单 `checks.csv`。通过项应在 Observed 填实查结论、Evidence 填同版记录路径或证据编号。不适用项须在上述两项之一注明理由。当前复核包含制造与装配文件，OUT 类须实查。脚本按 ID 和模块检测重复、漏项、缺证、未关闭项。默认取标准开工模板的模块和实表所含模块。已有项目或变体范围不同，用 `--topics power,rf` 等明确要求，避免整个专项被删后漏检。

| manifest.csv 字段 | 填法 |
|---|---|
| Revision、Variant | 同一修订和变体，例如 A、Base，与命令和目录一致 |
| Role | IBOM、BOM、PNP 各一项，OUTJOB 至少一项，分别登记每个制造或其他预期输出 |
| Path | 相对 Outputs/A/Base 的唯一文件路径，例如 Fab/board.drl。不要用绝对路径、父目录、通配符或符号链接 |
| SinceUTC | 受控源文件冻结且本次正式导出前记录的 UTC 下限，每行格式如 `2026-12-20T08:15:00Z`，按实际时间替换 |
| SHA256 | 经独立核实的本次交付物摘要。首次生成可留空获取候选摘要，报告会标待核。核对生成过程、源版、钻铣和装配后才可建立基准，再换新目录复查，不能机械照抄同一次输出 |

## 静默运行

从 Skill 根目录执行，按实际项目替换路径。报告位置必须是交付目录外全新的本地目录。

```sh
python scripts/release_check.py MyBoard --rev A --variant Base --manifest MyBoard/Review/A/Base/manifest.csv --assembly MyBoard/Review/A/Base/assembly.csv --html IBOM/board.html --bom Assembly/bom.csv --pnp Assembly/pnp.csv --out MyBoard/Review/A/Base/audit-01 --quiet
```

- `--html`、`--bom`、`--pnp` 相对 Outputs/修订/变体，须与清单精确对应。若文件另存于别的目录，先在新目录整理同版资料并保留来源。只核对当前变体，逐变体运行。
- 生成 UTF-8 的 `review.md` 和 `inventory.csv`，后者含清单内文件的实际大小、修改时间、SHA-256 和疑点。另列 Fab、Assembly、IBOM 目录内多出的文件。档案、旧版文件与预览放到交付目录以外。已知模拟标记、内置装配样本、预览 SVG、脚本回执不能当成正式产物。
- 退出 0 表示所列离线字段未见差异，1 表示差异或未关闭项，2 表示输入或执行错误。静默模式先读退出码和新报告。退出 2 时取消 `--quiet` 查看错误，不能沿用旧报告。
- 复用 `check_assembly.py` 的 HTML、实装 BOM、PnP 核对逻辑。工具只查明列的文件、部分模拟标记和表内证据字段，无法鉴别伪造、重命名、错误时钟或证据真伪，无法判定 CAM、实际板框、极性、角度、坐标基准和真实装配效果。最后回读同版源工程、输出和实查证据。
