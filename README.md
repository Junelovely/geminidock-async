# GeminiDock Async

[English](README.en.md) · [安装指南](docs/setup.md) · [MIT 许可证](LICENSE)

把独立任务交给 macOS 上的 Gemini 桌面应用，完成后在发起任务的 Orca 聊天中收到通知。也可以只保存本地回执。适合整理大量文档、独立编写测试或交付指定文件。

这是 [GeminiDock](https://github.com/hejingzhouai/geminidock) 的社区分支，基于 [ec3aa7c](https://github.com/hejingzhouai/geminidock/commit/ec3aa7c02becaa5241f075a9e12d2f41b79720bc)。修改版位于 **async** 分支。保留上游 MIT 许可证。与 Google、OpenAI 或 Orca 无官方关联。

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
