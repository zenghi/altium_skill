# 使用前更新 Skill

[一次性安装](../QUICKSTART.md)后，Codex 每次加载 `$altium-pcb` 执行[入口](../SKILL.md)的第一步。以 [zenghi/altium_skill 的 main](https://github.com/zenghi/altium_skill/commits/main/) 提交号为准。文档、脚本、模板、原生脚本源码及独立库和 IntLib 的索引一起更新。即使显示的版本号没变，索引提交也会触发更新。

这是 Skill 给 Codex 的执行步骤。直接运行查库或审板脚本、打开 AD 或空闲时不会触发。没有常驻进程或计划任务。检查只发出读取公开仓库的请求，不上传用户文件、工程路径或 PCB 数据。它不会更新 AD、已部署的 DelphiScript、MCP、InteractiveHtmlBomForAD、原始库文件或个人 SQLite。后两者的维护方式见[库同步](library-db.md)。

## 运行条件与保护

- 需要可信的 Python 3.9+、访问 GitHub 及写入安装目录与其上级目录的权限。只从实际安装路径调用。没有权限时跳过，遵守客户端的访问控制。不要在 Skill 目录里存放工程、私有库和输出文件。
- **安装包**由 [update_skill.py](../scripts/update_skill.py) 管理。安装时登记 `.altium-release.json`，后续先检查本地文件摘要。只忽略脚本目录下的 Python 字节码缓存。版本相同时只查主分支。更新时验证提交为后继版本，按固定 SHA 下载 ZIP，检查归档路径、提交标记、Skill 名称、关键文件和两张索引的摘要。先在同一磁盘暂存并回读，再切换目录。切换失败时尝试原位还原。
- **独立 Git 克隆**由 [update_git.py](../scripts/update_git.py) 管理。建议 Git 2.30+。只认官方 origin、干净的 main、独立的 .git 目录。通过 HTTPS 检查并仅允许快进。其他分支、本地领先、分叉、修改、未跟踪个人文件和进行中的合并均保留。无自动推送、变基、贮藏或重置。
- **首次升级**。早期安装包只在显式运行安装程序且内容匹配已知原版时自动迁移。手工复制 GitHub 源码且没有版本清单时，只在与当前 main 逐文件一致时接管。来源不明或夹有个人改动时先在技能目录以外备份。不要直接把新 ZIP 覆盖解压到旧目录。
- **信任与离线**。更新使用仓库发布的脚本，依赖 GitHub 和该仓库维护者的可信性。需要锁版、离线或自行审查更新时，在启动 Codex 前设置环境变量 `ALTIUM_PCB_OFFLINE=1`，恢复时移除。此开关仅关闭 Skill 更新。完全离线工作时还应在任务中明确要求离线。

## 诊断

在工程目录或其他安装目录以外的位置运行，替换为实际安装路径。以下命令会检查并尝试同步，显示一次结果。Windows 上不要把当前终端目录停在待替换的 Skill 内。

```powershell
$skill = Join-Path $HOME '.agents\skills\altium-pcb'
py -3 -I -B "$skill\scripts\update_skill.py"
Get-Content -LiteralPath "$skill\assets\knowledge\altium_index.json"
```

| 结果 | 含义与处理 |
|---|---|
| `current` / `updated` | 已是当前提交或已更新。ZIP 的 Skill 提交号见安装目录下的 .altium-release.json，Git 用 git rev-parse HEAD。altium_index.json 记录的是源库提交号 |
| `local` | 保留现场。先核对本地新增、修改、删除、Git 分支和来源，另存个人资料后再处理 |
| `offline` / `skipped` | 已禁用、网络或 API 限流、目录占用、并发检查、权限或校验异常。保留本版，下次调用重试。若切换期间系统异常中断且原路径缺失，先检查同级 .altium-new-*.previous 中留存的旧副本 |

入口的 `--before-use` 模式不弹窗，仅更新成功时向 Codex 返回 `updated`，用于重新读取本次任务的指令。手工诊断不加这个选项。可用以下命令离线复测安装、并发、回滚、索引校验和 Git 快进。在源码根目录运行。

```sh
python -B -m unittest discover -s scripts -p "test_update_*.py" -v
```
