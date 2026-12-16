# GeminiDock Async

[简体中文](README.md) · [MIT license](LICENSE)

A community fork of [GeminiDock at ec3aa7c](https://github.com/hejingzhouai/geminidock/commit/ec3aa7c02becaa5241f075a9e12d2f41b79720bc). The **async** branch adds detached completion monitoring, optional Orca chat notifications and local file checks for Gemini desktop tasks on macOS.

## Getting started

Install Xcode Command Line Tools and Python 3.9+, sign in to Gemini.app, connect a dedicated project folder in Task mode and grant Accessibility access to the host running the commands. Back up any existing GeminiDock installation before replacing it.

```bash
git clone -b async https://github.com/Junelovely/geminidock-async.git
cd geminidock-async
bash install.sh --dry-run
bash install.sh
~/.local/bin/gemini-app-run check
```

Replace the project path below. Prepare a conversation only if none is available. The second command submits a real Gemini task. Retrieve it with the returned task ID.

```bash
project="$HOME/Projects/example"
~/.local/bin/gemini-app-run prepare-pool --dir "$project" --count 1
echo 'Read README.md and summarize installation requirements.' |
  python3 ~/.local/share/geminidock/dock_call.py --dir "$project" --local --read-only
python3 ~/.local/share/geminidock/dock_call.py --task-id TASK_ID
```

## Integration

Run the installed mcp_server.py with Python over stdio. Use dispatch(dir, brief_text) or followup(dir, conv_id, text) with delivery set to local or orca. Collect with status(task_id, receipt=true). Keep the task ID if a notification is lost. Inspect result_path when result_truncated is true. Omit delivery for legacy behavior.

Orca mode needs ORCA_CLI_COMMAND and ORCA_AGENT_SESSION_ID from the originating chat. It sends a short status message via agent send --now, which may trigger another model turn. Normal dispatch leaves approval prompts to the user or an optional external helper. Automatic app restarts are off by default.

Use verify_unchanged=true for read-only work or deliverables for up to 64 allowed, required relative file paths. File checks run **after** completion. They cannot enforce isolation or undo changes. Use separate small workspaces. Python and JSON syntax checks do not run delivered code. Review business logic independently.

Gemini processes the submitted task and associated materials. Keep .gemini-task and /tmp/gemini-app-run-state private. Temporary receipts may be lost on cleanup. Run the offline tests listed in the [Chinese guide](README.md). Thanks to the upstream GeminiDock contributors.
