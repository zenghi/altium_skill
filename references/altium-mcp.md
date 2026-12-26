# coffeenmusic/altium-mcp · 从网表基线到试布和 DRC

按 [0.8.1 的清单](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/manifest.json)及源码核对，未在本机 AD 实测。适合在同一工程副本内小步改图、核连接和试布。先按[静默流程](quiet.md)处理已有资料，原生操作只用一个桥接服务，避免与其他脚本同时操作同一份文件。

## 可选接入 Codex

Windows 本机已审阅并部署该版本、独立 Python 环境已备齐依赖时，可按 [Codex MCP 配置](https://developers.openai.com/codex/mcp/)在本机 `config.toml` 增加以下 stdio 示例。替换为真实绝对路径。初次仅开放两个无需运行 AD 的工具，后续按任务把已核准工具名加入 `enabled_tools`，新会话核实实际列表和参数。

[打开 Codex 配置片段](../assets/mcp/altium-mcp.toml)。

- 上游 [start_server.py](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/start_server.py) 首次可能联网建环境。日常调用和 Skill 更新均不代装。注意 [交换目录](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L105) 为 `C:\Users\Public\altium_mcp`，含请求、回复与网表快照。先核实读写权限和保密要求。
- `get_server_status` 只确认服务、脚本及 X2.EXE 路径，不能证明 AD 正在运行。`check_schematic(path)` 只查已保存的图面问题。即使是 `list_open_documents` 也可能[启动 AD](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L682)。确需原生操作时先在系统确认已有实例、版本与路径，再核对文档的 `path / active / modified`。禁止用桥接命令试探是否运行。

## 一次受控修改

以下 P、S、B 分别表示同一隔离副本的 PrjPcb、SchDoc、PcbDoc 绝对路径。每项都显式传入对应路径。调用前记录板号、变体及预期差异。遇到超时、错误、漏项或活动文件不一致，停止写入，回读确认有无部分执行，禁止盲重试和覆盖原件。

1. [compare_netlist](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L8305) 先传 `project_path=P, against="", save_as="A01_before"`，每批用新名称并核对 `saved_as`。改后传 `project_path=P, against="A01_before", save_as=""`。核对 `compared_with`、未保存页、截断和逐针差异。首次仅存快照，默认的 last 会滚动覆盖。此处比较同一路径工程两次编译结果，含未保存编辑。原理图对板另用 `preview_eco(project_path=P, pcb_path=B)`，查跳过项，按[网表与 ECO](ad-review.md)复核。
2. [edit_schematic](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L2650) 传 `sheet_path=S, operations=[…], unit="mm", save=false`。这会实际修改内存，一项失败后其余项可能继续。先读 `get_schematic_pins`，移动或放件后重新读针，再单独连线。检查 `errors`、警告、连接点、首脚、极性、UID 和封装，复比网表及 ERC 后再保存副本。
3. [place_components](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L3381) 先用 `get_layout` 带 `include_pads=true` 查锁定、面别、原点、邻件和铜。只提交已批准且未锁定的 `placements`，指定 `board_path=B`。坐标为相对板原点的绝对 mil，角度逆时针，翻面会镜像。不可照搬 QuietPCB 的绝对 mm 坐标。核对 `placed_count`、`missing_designators` 和逐件回读，复查已有布线、去耦回路与机械干涉。
4. [route_connections](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L5742) 默认会写铜。先限定普通低速网试算，例如 `board_path=B, nets=["LED_EN"], layers=["Top Layer"], dry_run=true`。检查 `failed / track_list / via_list / widths`。算法忽略铺铜障碍，可能退到最小线宽，缺规则时有回退值。逐段核[居中等宽直出](launches.md)、最短可行路径、换层与回流，孔径和外径分别至少 0.30 和 0.50 mm，并按电流及工艺加严。射频、差分、开关热环路、敏感采样和净空边界单独设计。通过后才可在副本应用并比对实际结果。
5. 重铺 `repour_polygons`，查实铜、全板 `get_unrouted_connections`。最后才用 [run_drc](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L7614) 指定 `board_path=B`，不加筛选。它会前置板、驱动对话框，可能弹报告。核实本轮 `success` 和 `ran` 均真、规则及选项齐全、报告路径时间和总违规数相符。`complete=false` 表示达到上限，缺该字段也需查原报告。空列表不能证明通过。

## 封装与 3D

先查 [zenghi/altium_lib](orientation.md)。缺件时优先评估 [create_footprints_batch](https://github.com/coffeenmusic/altium-mcp/blob/e4b2263499082a03a32f0fa74cb67f989e087763/server/main.py#L2387) 的 `MODEL3D`，核 STEP 的 XYZ 偏移（mil）、转角（度）和[机械层配对](layers.md)。`EDITFOOTPRINT` 只追加模型，防止重复叠放。检查 `problems` 与 `primitive_errors`，保存库副本后用 `get_footprint_primitives` 回读 `bodies_3d`。简版 `create_pcb_footprint` 固定在左上角留丝印缺口，必须对照手册确认真实 1 脚。装配交付仍用 [InteractiveHtmlBomForAD](ibom.md)。
