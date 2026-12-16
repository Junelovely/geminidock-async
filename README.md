# GeminiDock Async

**v0.1.0 · Public Preview**　/　[配套 Skill](#安装配套-skill)　/　macOS　/　[AutoAllow](https://github.com/Junelovely/autoallow)

[English](README.en.md) · [安装指南](docs/setup.md) · [MIT 许可证](LICENSE)

把独立任务交给 macOS 上的 Gemini 桌面应用，完成后在发起任务的 Orca 聊天中收到通知。也可以只保存本地回执。适合整理大量文档、独立编写测试或交付指定文件。

## 让本机等结果，把模型留给下一步工作

| Codex 总 Token | 任务耗时 | 等待期间模型轮询 | MCP 调用 |
|:---:|:---:|:---:|:---:|
| **减少 41.5%** | **缩短 31.0%** | **0 次** | **2 次** |
| 201,052 → 117,583 | 287 秒 → 198 秒 | 本地进程检查 | 派发、回收 |

[查看 Muse Hub 实测与计算方法](docs/benchmarks/README.md) · [下载脱敏数据](docs/benchmarks/muse-hub.csv) · [配套审批指南](https://github.com/Junelovely/autoallow/blob/main/README.zh-CN.md#搭配-geminidock-async)

以上是早期本地 MCP 与 Async 的跨批次单次记录，未测试未修改的上游。**同轮纯 Codex 更快**，用时 36 秒、总计 84,233 个 Token。若只看未缓存输入加输出，Async 比同轮纯 Codex 少 9.95%。这些数字不能换算成订阅额度。

## 谁在等待任务完成

```mermaid
sequenceDiagram
    participant C as Codex 原线程
    participant D as GeminiDock
    participant G as Gemini 桌面版
    rect rgb(225,235,247)
        Note over C,G: 早期本地 MCP
        C->>D: 派发任务
        D->>G: 提交任务
        C->>D: 等待或按编号查状态
        Note over C: 本次同时检索了源码
        G-->>D: 写入结果文件
        D-->>C: 返回结果
    end
    rect rgb(214,242,226)
        Note over C,G: Async
        C->>D: ① 派发，取得任务编号
        D->>G: 提交任务
        Note over C: 可结束当前轮次
        Note over D: 本地等待，模型无需轮询
        G-->>D: 写入结果文件
        D->>D: 核对范围、格式与完成标记
        D-->>C: 本地回执就绪，Orca 可选通知
        C->>D: ② 取回摘要，按需核验
    end
```

两组实测均调用了两次 MCP。区别在于 Async 把等待交给了本地程序，回执就绪后再恢复原线程。Orca 通知单独验证，跑分使用本地回执。

这是 [GeminiDock](https://github.com/hejingzhouai/geminidock) 的社区分支，基于 [ec3aa7c](https://github.com/hejingzhouai/geminidock/commit/ec3aa7c02becaa5241f075a9e12d2f41b79720bc)。修改版位于 **async** 分支。保留上游 MIT 许可证。与 Google、OpenAI 或 Orca 无官方关联。

## 什么时候选 Async

例如，你让 Codex 改后端，同时把测试文件交给 Gemini。指定 `deliverables=["tests/test_report.py"]` 后，本机程序在任务完成时检查文件是否存在、语法是否正确，以及是否有清单外的文件发生变化。Orca 可以把完成消息送回发起任务的聊天。你仍需运行测试确认业务行为。两个任务请使用独立工作目录，避免把另一方的改动算进本次验收。

### 与上游的区别

对照 [上游 v1.4.0 的 MCP 服务](https://github.com/hejingzhouai/geminidock/blob/81cc6e13d215dcbcd4b0bbf6c276a70d528607bb/mcp_server.py) 和 [任务执行器](https://github.com/hejingzhouai/geminidock/blob/81cc6e13d215dcbcd4b0bbf6c276a70d528607bb/gemini-app-run)。两个版本均支持后台派发、按编号查进度和在同一对话追问。

| 场景 | 上游 GeminiDock | GeminiDock Async |
| --- | --- | --- |
| 等长任务 | 客户端按任务 ID 查询 | 本地进程等待，可在完成时通知原 Orca 聊天 |
| 读长报告 | 按编号查询时带回已有结果正文 | 运行中默认不传正文，支持摘要、截断标记和按需全文 |
| 核对文件 | 根据任务结果和质量检查规则验收 | 可核对前后哈希、交付清单、清单外改动、Python 和 JSON 语法 |
| 遇到审批 | 运行中可处理部分标准工具确认 | 常规轮询只查状态，人工或独立 AutoAllow 负责审批 |
| 桌面操作 | 内置慢响应自动重启机制 | 默认不自动重启，发送前复查目标和草稿，回执不明时避免再次点击发送 |

**取舍**　Async 从较早的上游提交分支开发，没有同步上游 v1.4.0 的所有更新。需要上游最新特性时优先选择原版。哈希核验会增加磁盘读取，通知也可能触发模型推理。这里不承诺固定的 Token 节省比例。

## 配套使用 AutoAllow

**[AutoAllow 中文说明](https://github.com/Junelovely/autoallow/blob/main/README.zh-CN.md) · [下载 v0.1.0 预览版](https://github.com/Junelovely/autoallow/releases/tag/v0.1.0)**

只需要派发任务和接收结果时，可以手动审批。希望切到其他窗口后继续处理常规审批时，需要另装 AutoAllow 或自行处理提示。两个项目独立安装，使用同一个 Gemini 桌面应用，无需配置额外的连接服务。

1. 先单独跑通下方的只读示例。退出旧 GeminiAutoAllow 和其他自动点击工具，避免同时操作一张卡片。
2. 安装 AutoAllow，单独授予它 macOS 辅助功能权限。首次启动默认为「演练」，只记录判断，不会点击。
3. 在可信测试目录检查菜单栏盾牌中的「最近审批记录」。需要自动处理时先暂停，再选择「严格」或「标准」并恢复。跨会话切换按需开启。
4. 公开版 v0.1.0 会保留「始终允许」、文件数量超限的备份「继续」等提示给用户处理。若任务停在 needs_attention，请查看 Gemini 中的原卡片，勿重复派发。

自动模式可能允许命令执行或工具访问。陌生项目建议保持演练，关闭跨会话切换。AutoAllow 不随本仓库打包。

## 快速开始

需要 macOS、已登录并支持任务模式的 Gemini.app、Python 3.9+ 和 Xcode Command Line Tools。先在 Gemini 里关联一个专用项目目录，再为运行命令的宿主授予 macOS 辅助功能权限。安装与上游共用默认路径，会替换同名程序，请先备份本地修改。

```bash
git clone -b async https://github.com/Junelovely/geminidock-async.git
cd geminidock-async
bash install.sh --dry-run
bash install.sh
~/.local/bin/gemini-app-run check
```

把下面的路径替换为已关联的项目。首次使用且没有空闲会话时，先运行第一条命令建立一个会话。第二条命令会向 Gemini 提交真实任务。

```bash
project="$HOME/Projects/example"
~/.local/bin/gemini-app-run prepare-pool --dir "$project" --count 1
printf '%s\n' '阅读 README.md，概括三条安装要求。' |
  python3 ~/.local/share/geminidock/dock_call.py --dir "$project" --local --read-only
```

保留返回的 task_id，稍后将下面的 TASK_ID 替换为实际编号。收到 running 时继续使用原编号，避免重复派发。

```bash
python3 ~/.local/share/geminidock/dock_call.py --task-id TASK_ID
```

在 Orca 聊天内省略 `--local` 可启用通知。需要本机 Orca CLI 支持 `agent show` 与 `agent send --now`，并由宿主提供 ORCA_CLI_COMMAND 和 ORCA_AGENT_SESSION_ID。通知只带任务 ID 和状态，会向原聊天发送一条消息，可能触发模型用量。关闭的聊天或上下文缺失时不能保证送达，仍可凭编号回收。

## 安装配套 Skill

| 谁负责主导 | 使用哪个 Skill |
|---|---|
| Codex 把任务交给 Gemini | [gemini-app](skills/gemini-app/SKILL.md)，装在 Codex 一侧，按下方命令接入 |
| Gemini 需要 Codex 独立复核 | [codex-cli](skills/codex-cli/SKILL.md)，可选。若 Gemini 支持导入 Skill，单独导入此目录。宿主机需已有可用的 Codex CLI 和已授权的终端工具 |

先完成上面的 install.sh，再在仓库根目录运行以下命令。脚本把 Skill 安装到 `~/.agents/skills/gemini-app`，为 Codex 创建软链接并更新 `~/.codex/config.toml` 的 Gemini MCP 配置。已有自定义内容请先备份。`--no-agents-md` 保留原有全局规则。

```bash
bash scripts/setup-agent.sh --agent codex --no-agents-md --dry-run
bash scripts/setup-agent.sh --agent codex --no-agents-md
```

重新加载客户端后，在已关联的项目里试用：

> $gemini-app 只读当前项目的 README.md，归纳三条安装要求，不改源码。

也可以直接调用 MCP。旧连接可用[状态查询脚本](skills/gemini-app/scripts/status.py)。不要把正向 gemini-app 装进 Gemini，也不要让两个 Skill 互相递归调用。[其他客户端接入](docs/agents.md)。

## MCP 接入

以 `python3` 启动安装目录下的 `mcp_server.py`，使用标准输入输出通信。已有连接需要重新加载工具定义。省略 delivery 沿用上游同步或后台模式。

| 工具 | 参数和用途 |
| --- | --- |
| dispatch | dir 为绝对目录，brief_text 为任务书，delivery 选 local 或 orca |
| followup | 指定 dir、conv_id、text 和 delivery，在原会话追问 |
| status | task_id 加 receipt=true 取本地验收回执。full_result=true 读取完整正文。普通状态查询支持 wait_seconds 和 compact |

只读任务附加 `verify_unchanged=true`。开发任务可改用 `deliverables`，例如 `["src/report.py", "tests/test_report.py"]`，命令行则重复指定 `--deliver`。两种检查互斥。交付列表上限 64 个相对路径，每个文件须存在且非空，至少一个有变化。单个 Python 或 JSON 文件超过 4 MiB 时转为人工复核。语法检查不会运行交付代码或单元测试。

## 使用边界

- 文件核验在任务完成后进行，无法阻止写入或回滚。检查比较工作目录文件内容及链接指向，排除 .git、.gemini-task 等运行目录。并发修改同一目录也可能触发 review。建议使用独立的小目录。
- 程序检查完成标记、结果路径和会话信息。摘要超过 1,200 字符会标明截断。review、timeout 或通知失败时先检查原任务及文件。不要把回执当作可执行命令。
- 日常派发不代点授权或备份确认。可由用户手动处理，外部 AutoAllow 可选，未随本仓库分发。自动重启默认关闭。桌面应用升级、会话切换和权限变化可能影响辅助功能操作。
- 任务书与结果保存在项目的 .gemini-task 下。默认状态、日志和回执位于 /tmp/gemini-app-run-state，系统清理后可能丢失。任务及关联材料会由 Gemini 处理。请勿提交个人数据、令牌或运行日志。
- 无法保证节省 Token。小修改和需要频繁调试的任务通常适合直接完成。

## 本地验证

```bash
python3 -B -m unittest test_dock_async test_p1_status test_mcp_server
swiftc -O -framework Cocoa -framework ApplicationServices ax_helper.swift -o gemini-ax-helper
python3 -B -m unittest discover
```

感谢原项目作者和贡献者提供 Gemini 桌面端桥接、会话管理和 MCP 基础。更多设置见 [宿主配置](docs/agents.md)。上游旧指南中涉及自动审批和重启的描述以本页为准。
