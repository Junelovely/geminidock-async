# GeminiDock Async

**v0.1.0 · Public Preview**　/　[Skills](#install-the-companion-skills)　/　macOS　/　[AutoAllow](https://github.com/Junelovely/autoallow)

[简体中文](README.md) · [MIT license](LICENSE)

A community fork of [GeminiDock at ec3aa7c](https://github.com/hejingzhouai/geminidock/commit/ec3aa7c02becaa5241f075a9e12d2f41b79720bc). The **async** branch adds detached completion monitoring, optional Orca chat notifications and local file checks for Gemini desktop tasks on macOS.

## Let the local process wait

| Codex tokens | Elapsed time | Model polls while waiting | MCP calls |
|:---:|:---:|:---:|:---:|
| **41.5% fewer** | **31.0% shorter** | **0** | **2** |
| 201,052 → 117,583 | 287 s → 198 s | Local monitoring | Submit and collect |

[Muse Hub benchmark](docs/benchmarks/README.en.md) · [Aggregate CSV](docs/benchmarks/muse-hub.csv) · [Companion setup](https://github.com/Junelovely/autoallow#pairing-with-geminidock-async)

One run per configuration across two batches, comparing our earlier local MCP workflow with Async. We did not benchmark upstream. **Codex alone was faster** in the same batch at 36 seconds and 84,233 total tokens. Async used 9.95% less uncached input plus output. Subscription savings are unknown.

## Who waits for the result?

```mermaid
sequenceDiagram
    participant C as Codex thread
    participant D as GeminiDock
    participant G as Gemini Desktop
    rect rgb(225,235,247)
        Note over C,G: Earlier local MCP
        C->>D: Submit
        D->>G: Start task
        C->>D: Wait or check status
        Note over C: Also searched source in this run
        G-->>D: Write result file
        D-->>C: Return result
    end
    rect rgb(214,242,226)
        Note over C,G: Async
        C->>D: 1. Submit and get task ID
        D->>G: Start task
        Note over C: Turn can end
        Note over D: Local wait without model polling
        G-->>D: Write result file
        D->>D: Check scope, format and completion
        D-->>C: Receipt ready, optional Orca alert
        C->>D: 2. Collect and verify
    end
```

Both recorded runs made two MCP calls. Async resumed the original thread after a local receipt appeared. Orca delivery was verified separately.

## Why choose Async?

Both editions already support background dispatch and follow-ups. Compared with the [upstream v1.4.0 MCP server](https://github.com/hejingzhouai/geminidock/blob/81cc6e13d215dcbcd4b0bbf6c276a70d528607bb/mcp_server.py) and [runner](https://github.com/hejingzhouai/geminidock/blob/81cc6e13d215dcbcd4b0bbf6c276a70d528607bb/gemini-app-run), this fork adds:

- Detached monitoring and an optional completion message to the originating Orca chat.
- Compact receipts and explicit truncation flags. Full text is available on demand.
- Before/after hashes, required files, out-of-scope change reporting and Python/JSON syntax checks.
- External approval handling, an extra conversation and draft check before sending, and opt-in app restarts.

This fork branched earlier and does not include every upstream v1.4.0 change. Hashing can be expensive and notifications may start a model turn. No fixed token savings are promised.

## Optional companion: [AutoAllow](https://github.com/Junelovely/autoallow)

Manual approval works without any helper. For automated handling of routine prompts, install the [AutoAllow v0.1.0 preview](https://github.com/Junelovely/autoallow/releases/tag/v0.1.0) separately, quit older approval helpers and grant Accessibility access. Both tools observe the same Gemini desktop app. No additional bridge is required.

First launch uses Dry Run and leaves prompts untouched. Review the menu bar history on a trusted project before switching modes. Automatic modes may allow commands or tool access. The public preview leaves persistent grants and file-limit backup confirmations to you. Review pending prompts in Gemini before retrying. Keep cross-chat switching off on unfamiliar projects.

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

## Install the companion skills

| Who leads? | Skill and installation |
|---|---|
| Codex delegates to Gemini | [gemini-app](skills/gemini-app/SKILL.md) · Install on the Codex side using the commands below. |
| Gemini requests a Codex review | [codex-cli](skills/codex-cli/SKILL.md) · Optional. Import this folder separately into Gemini if skill import is available. Requires a working host Codex CLI and authorized terminal integration. |

After running install.sh, run the following from the repository root. The setup script installs the shared skill, links it into Codex and updates the Gemini MCP entry in ~/.codex/config.toml. Back up custom skills and settings first. The flag leaves global AGENTS.md untouched.

```bash
bash scripts/setup-agent.sh --agent codex --no-agents-md --dry-run
bash scripts/setup-agent.sh --agent codex --no-agents-md
```

Reload the client and try: `$gemini-app Read README.md in this connected project and summarize the installation steps. Do not modify source files.`

The MCP server can also be used directly. The [status helper](skills/gemini-app/scripts/status.py) supports older clients. Do not install the forward skill inside Gemini or chain the two skills recursively. [Other clients](docs/agents.md).

## Integration

Run the installed mcp_server.py with Python over stdio. Use dispatch(dir, brief_text) or followup(dir, conv_id, text) with delivery set to local or orca. Collect with status(task_id, receipt=true). Keep the task ID if a notification is lost. Inspect result_path when result_truncated is true. Omit delivery for legacy behavior.

Orca mode needs ORCA_CLI_COMMAND and ORCA_AGENT_SESSION_ID from the originating chat. It sends a short status message via agent send --now, which may trigger another model turn. Normal dispatch leaves approval prompts to the user or an optional external helper. Automatic app restarts are off by default.

Use verify_unchanged=true for read-only work or deliverables for up to 64 allowed, required relative file paths. File checks run **after** completion. They cannot enforce isolation or undo changes. Use separate small workspaces. Python and JSON syntax checks do not run delivered code. Review business logic independently.

Gemini processes the submitted task and associated materials. Keep .gemini-task and /tmp/gemini-app-run-state private. Temporary receipts may be lost on cleanup. Run the offline tests listed in the [Chinese guide](README.md). Thanks to the upstream GeminiDock contributors.
