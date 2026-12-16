#!/usr/bin/env python3
"""Use the installed stdio server when a long-lived client has an older tool schema."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task-id")
    p.add_argument("--dir", default=".")
    p.add_argument("--conv-id")
    p.add_argument("--model",default="Neon")
    p.add_argument("--local",action="store_true")
    scope=p.add_mutually_exclusive_group()
    scope.add_argument("--read-only",action="store_true")
    scope.add_argument("--deliver",action="append",help="预期交付的相对文件名，可重复")
    args=p.parse_args()
    if args.task_id:
        name="status"
        data=dict(task_id=args.task_id,receipt=True,compact=True)
    else:
        name="followup" if args.conv_id else "dispatch"
        data=dict(dir=str(Path(args.dir).resolve()),model=args.model,delivery="local" if args.local else "orca",
                  verify_unchanged=args.read_only)
        if args.deliver:
            data["deliverables"]=args.deliver
        brief=sys.stdin.read().strip()
        if not brief:
            p.error("任务书不能为空")
        if args.conv_id:
            data.update(conv_id=args.conv_id,text=brief)
        else:
            data.update(brief_text=brief)
    req=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=data))
    server=Path(__file__).resolve().with_name("mcp_server.py")
    out=subprocess.check_output([sys.executable,str(server)],text=True,input=json.dumps(req)+"\n")
    res=json.loads(out)["result"]
    print(res["content"][0]["text"])
    return int(bool(res.get("isError")))

if __name__=="__main__":
    sys.exit(main())
