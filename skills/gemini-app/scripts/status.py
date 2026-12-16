#!/usr/bin/env python3
"""Read a single Gemini task through the installed local MCP adapter."""
import argparse
import os
import sys
from pathlib import Path
install = Path(os.environ.get("GEMINIDOCK_DIR") or os.environ.get("GEMINI_APP_KIT_DIR")
               or Path.home()/".local/share/geminidock")
if not (install/"mcp_server.py").is_file():
    parser_dir = Path(__file__).resolve().parents[3]
    if not (parser_dir/"mcp_server.py").is_file():
        sys.exit("Install GeminiDock Async first or set GEMINIDOCK_DIR.")
    install = parser_dir
sys.path.insert(0, str(install))
import mcp_server
parser = argparse.ArgumentParser()
parser.add_argument("task_id")
parser.add_argument("--full", action="store_true")
parser.add_argument("--wait", type=float, default=0, help="等待完成或待审批，最多145秒")
parser.add_argument("--compact", action="store_true")
args = parser.parse_args()
if not args.task_id or not all(c.isalnum() or c in "-_" for c in args.task_id):
    parser.error("需要任务 ID 或 PID")
result = mcp_server._run_status(task_id=args.task_id, full_result=args.full, wait_seconds=args.wait, compact=args.compact)
print(result["content"][0]["text"])
sys.exit(1 if result.get("isError") else 0)
