# Muse Hub benchmark

[Home](../../README.en.md) · [简体中文](README.md) · [Aggregate CSV](muse-hub.csv)

Async used 83,469 fewer Codex tokens and finished 89 seconds sooner than our earlier MCP workflow. In the same batch, Codex alone finished 162 seconds sooner than Async and used 33,350 fewer total tokens.

## Task and environment

On 2026-12-16 we used macOS, Codex CLI (gpt-6.3-astra, low) and Gemini Desktop (Neon). All five workspaces matched the same SHA-256 manifest covering 27 Python files and 21,484 lines. The amount actually read varied. We ran each configuration once.

The task was a static review of HTTP 206/416 handling, stale CLI download fragments, worker resume support and cancellation propagation to subprocesses. We requested file and line references, test names or gaps, and one untested edge case with expected behavior. Responses were requested in Chinese, limited to 550 characters. Project execution, edits and network access were excluded. All completed runs covered the four flows. Some answers exceeded the length target. We did not score correctness independently or measure parallel development throughput.

| Batch and mode | Input | Cached subset | Output | Total | Uncached + output | Seconds | MCP calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Codex alone | 102,303 | 80,067 | 706 | 103,009 | 22,942 | 55 | 0 |
| A · Earlier MCP | 199,918 | 173,970 | 1,134 | 201,052 | 27,082 | 287 | 2 |
| A · Lean MCP | 145,650 | 133,324 | 1,217 | 146,867 | **13,543** | 345 | 3 |
| B · Codex alone | 83,574 | 59,779 | 659 | **84,233** | 24,454 | **36** | 0 |
| B · Async | 116,627 | 95,562 | 956 | 117,583 | 22,021 | 198 | 2 |

Batch A used our own earlier MCP integration. Codex searched source while waiting in the earlier run and deferred verification in the lean run. A separate attempt found no available conversation. Including that failure adds 58,310 tokens and 51 seconds to the earlier run, bringing it to 259,362 tokens and 338 seconds. The table compares completed runs only.

In batch B, Codex submitted the task via followup and ended its turn. A local process watched for a receipt, resumed the same thread, then Codex used status and checked selected source lines. The model made no intermediate polling calls. Orca notification delivery was tested separately. Both CLI turns are included. The resumed counter was cumulative, verified against six per-request deltas. Dispatch used 56,305 tokens and acceptance added 61,278.

## Interpreting the numbers

Total = input + output. Uncached + output = total − cached input. Relative change = (Async − baseline) / baseline.

| Async compared with | Total | Uncached + output | Time |
|---|---:|---:|---:|
| Earlier local MCP (A) | −41.52% | −18.69% | −31.01% |
| Codex alone (B) | +39.59% | −9.95% | +450.00% |

The upstream release was not benchmarked. Cache state, session history, response length and verification scope varied. These observations cannot establish causation or predict quota savings. Only measured Codex CLI work is counted. External coordination, setup and smoke tests are excluded. Gemini's internal usage was unavailable. The CSV omits private source, event logs and session identifiers.
