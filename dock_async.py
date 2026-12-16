"""Optional local completion monitor. No Gemini or Codex calls in the wait loop."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

ACTIVE = {"starting", "queued", "running", "dispatching", "working", "needs_attention"}
ID = re.compile(r"[A-Za-z0-9_-]{1,100}")


def atomic(path, data):
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    with tmp.open("x", encoding="utf8") as f:
        os.chmod(tmp, 0o600)
        json.dump(data, f, ensure_ascii=False)
    tmp.replace(path)


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}


def command(*args):
    return subprocess.check_output(args, text=True, timeout=25, stderr=subprocess.PIPE)


def session():
    sid = os.environ.get("ORCA_AGENT_SESSION_ID", "")
    cli = os.environ.get("ORCA_CLI_COMMAND", "")
    if not cli or not sid:
        raise ValueError("missing_orca_session")
    info = json.loads(command(cli, "agent", "show", sid, "--json"))["result"]
    if info.get("orcaSessionId") != sid or info.get("kind") != "chat" or len(info.get("places", [])) != 1:
        raise ValueError("ambiguous_orca_session")
    return sid


def preflight(cli, root, cid, delivery, state):
    if not root.is_dir() or delivery not in ("orca", "local"):
        raise ValueError("invalid_directory_or_delivery")
    sid = session() if delivery == "orca" else ""
    command(cli, "check")
    mount = json.loads(command(cli, "resolve-mount", "--dir", str(root), "--json"))
    if not mount.get("ok") or mount.get("folder_mode") not in ("parent", "exact") or not mount.get("active_user_alias"):
        raise ValueError("account_or_mount_unavailable")
    if cid:
        entry = read(state/"conv_pool.json").get("conversations", {}).get(cid, {})
        if entry.get("mount_dir") and Path(entry["mount_dir"]).resolve() != Path(mount["mount_dir"]).resolve():
            raise ValueError("mount_mismatch")
        data = json.loads(command(cli, "conv-health", "--conv-id", cid, "--json"))
        status = data.get("status", {})
        if not data.get("ok") or not status.get("conv_found") or any(status.get(k, True) for k in ("in_progress","sidebar_busy","needs_attention")):
            raise ValueError("conversation_unavailable")
    # Native dispatch checks candidates under the existing dispatch lock.
    return sid, mount["active_user_alias"]


def snapshot(root):
    files = {}
    for base, dirs, names in os.walk(root, onerror=lambda e: (_ for _ in ()).throw(e)):
        dirs[:] = [d for d in dirs if d not in (".git", ".gemini-task")]
        links = [d for d in dirs if (Path(base)/d).is_symlink()]
        dirs[:] = [d for d in dirs if d not in links]
        for name in names + links:
            p = Path(base)/name
            if p.is_symlink():
                files[str(p.relative_to(root))] = "link:" + os.readlink(p)
                continue
            if not p.is_file():
                continue
            digest = hashlib.sha256()
            with p.open("rb") as stream:
                for chunk in iter(lambda: stream.read(262144), b""):
                    digest.update(chunk)
            files[str(p.relative_to(root))] = digest.hexdigest()
    return files


def outputs(root, args):
    names = args.get("deliverables")
    if names is None:
        return []
    if (args.get("verify_unchanged") or not isinstance(names, list)
            or not 1 <= len(names) <= 64):
        raise ValueError("invalid_deliverables")
    for name in names:
        if not isinstance(name, str) or not name or not name.isprintable():
            raise ValueError("invalid_filename")
        path = Path(name)
        if (not path.parts or path.is_absolute() or path.as_posix() != name
                or {"..", ".git", ".gemini-task"}.intersection(path.parts)
                or (root/path).resolve() != root/path or (root/path).is_dir()):
            raise ValueError("invalid_output_path")
    return sorted(set(names))


def reject_constant(value):
    raise ValueError("invalid_json_number")


def inspect_outputs(root, names, changed, current, receipt):
    unexpected = sorted(set(changed) - set(names))
    missing = sorted(set(names) - current.keys())
    if unexpected or missing or not changed:
        receipt.update(status="review", error="scope_or_missing_change",
                       unexpected=unexpected[:8], missing=missing[:8])
        return
    receipt["checks"].append("scope")
    for name in names:
        path = root/name
        try:
            if path.resolve() != path or not path.is_file() or not path.stat().st_size:
                raise ValueError("empty_or_invalid_file")
            suffix = path.suffix.lower()
            if suffix in (".py", ".json"):
                if path.stat().st_size > 4 * 1024 * 1024:
                    raise ValueError("too_large_for_static_check")
                data = path.read_bytes()
                if suffix == ".py":
                    compile(data, name, "exec", dont_inherit=True)
                else:
                    json.loads(data, parse_constant=reject_constant)
        except (SyntaxError, ValueError, RecursionError, OSError, OverflowError) as exc:
            receipt.update(status="review", error=type(exc).__name__, file=name,
                           line=getattr(exc, "lineno", None),
                           detail=str(getattr(exc, "msg", exc))[:120])
            return
    receipt["checks"].append("nonempty")
    for suffix in (".py", ".json"):
        if any(n.lower().endswith(suffix) for n in names):
            receipt["checks"].append(suffix[1:] + "_syntax")


def check(job, meta):
    root = Path(job["root"])
    path = root/".gemini-task"/job["task_id"]/"result.md"
    if meta.get("result_path") != str(path) or path.resolve() != path or not path.is_file():
        raise ValueError("invalid_result_path")
    if job["cid"] and meta.get("conv_id") != job["cid"]:
        raise ValueError("conversation_mismatch")
    with path.open(encoding="utf8") as f:
        text = f.read(1000001).strip()
    lines = text.splitlines()
    if len(text)>1000000 or len(lines)<2 or lines[-1].strip()!="DONE":
        raise ValueError("incomplete_result")
    body = "\n".join(lines[:-1]).strip()
    if not body or re.match(r"^(?:[#>* -]*状态\s*[:：]\s*)?(?:partial|blocked|部分完成|未完成|阻塞)", body, re.I):
        raise ValueError("partial_or_blocked")
    receipt = {"status":"done","task_id":job["task_id"],"result":body[:1200],
               "result_truncated":len(body)>1200,"result_path":str(path),"checks":["DONE","path"]}
    if job.get("baseline") is not None:
        current = snapshot(root)
        old = job["baseline"]
        changed = sorted(k for k in old.keys() | current.keys() if old.get(k)!=current.get(k))
        receipt.update(changed_count=len(changed),changed_files=changed[:8])
        if job.get("deliverables"):
            inspect_outputs(root, job["deliverables"], changed, current, receipt)
        elif changed:
            receipt.update(status="review", error="source_changed")
        else:
            receipt["checks"].append("unchanged")
    return receipt


def notify(folder, job, result):
    if not job["sid"] or (folder/"sent.json").exists():
        return
    if session()!=job["sid"]:
        raise ValueError("session_changed")
    # Only fixed fields go to the chat. Never forward generated instructions.
    message = f"[GeminiDock] {job['task_id']} {result['status']}。请按任务 ID 回收结果，勿重派。"
    with (folder/"sending").open("x") as f:
        f.write(str(time.time()))
    raw = command(os.environ["ORCA_CLI_COMMAND"], "agent","send",job["sid"],message,"--now","--json")
    ack = json.loads(raw)["result"]
    if ack.get("status")!="accepted" or ack["receipt"]["orcaSessionId"]!=job["sid"]:
        raise ValueError("notification_unconfirmed")
    atomic(folder/"sent.json",{"request_id":ack["receipt"]["requestId"],"time":time.time()})


def monitor(folder, *, recover=False):
    job = read(folder/"job.json")
    tid = job["task_id"]
    final = folder/"receipt.json"
    meta_path = folder.parent.parent/"tasks"/f"{tid}-{job['pid']}.json"
    result = read(final)
    while not result:
        meta = read(meta_path)
        status = meta.get("status")
        if meta and (meta.get("pid")!=job["pid"] or meta.get("task_id")!=tid):
            result = {"status":"failed","error":"identity_mismatch"}
        elif status=="done":
            try:
                result = check(job,meta)
            except (ValueError,OSError) as exc:
                result = {"status":"review","error":str(exc)[:160]}
        elif status and status not in ACTIVE:
            result = {"status":"attention" if meta.get("exit_code")==17 else "failed",
                      "exit_code":meta.get("exit_code"),"error":str(meta.get("error",""))[:220]}
        elif time.time() >= job["until"]:
            result = {"status":"timeout","error":"check_native_status_before_retry"}
        elif recover:
            return
        else:
            time.sleep(1)
    result.update(task_id=tid,elapsed_sec=round(time.time()-job["start"],2))
    if not final.exists():
        atomic(final,result)
    if recover:
        return
    try:
        notify(folder,job,result)
    except Exception as exc:
        atomic(folder/"notice_error.json",{"reason":type(exc).__name__,"uncertain":(folder/"sending").exists()})


def collect(state, tid):
    folder = state/"completions"/tid
    if not (folder/"job.json").is_file():
        return {}
    final = folder/"receipt.json"
    if not final.exists():
        # If the observer stopped, reconstruct terminal results without a second notification.
        monitor(folder, recover=True)
    receipt = read(final)
    if not receipt:
        return {"status":"running","task_id":tid,"result_deferred":True}
    if (folder/"notice_error.json").exists():
        receipt["notification_error"] = True
    return receipt


def start(server, args, cid):
    delivery = args["delivery"]
    root = Path(args["dir"]).expanduser().resolve()
    state = server.STATE_DIR
    names = outputs(root, args)
    sid, account = preflight(server.CLI_BIN,root,cid,delivery,state)
    baseline = snapshot(root) if names or args.get("verify_unchanged") is True else None
    timeout = server._resolve_timeout_minutes(args)
    if not 0 < timeout <= 1440:
        raise ValueError("invalid_timeout")
    start_time = time.time()
    brief = args["text" if cid else "brief_text"]
    if names:
        brief = ("除本次任务结果外，仅允许修改以下文件，均须非空，至少一项有变更：" +
                 json.dumps(names, ensure_ascii=False) + "\n" + brief)
    elif baseline is not None:
        brief = "只读任务，仅允许写本次任务目录的结果文件。\n"+brief
    res = server._run_dispatch(str(root),brief,timeout,conv_id=cid,background=True,model=args.get("model",""))
    if res.get("isError"):
        return res
    data = json.loads(res["content"][0]["text"])
    tid = data["task_id"]
    if not ID.fullmatch(tid):
        return res
    try:
        meta = server._find_task_by_id(tid)
        pid = data.get("pid") or meta["pid"]
        folder = state/"completions"/tid
        folder.mkdir(mode=0o700,parents=True,exist_ok=False)
        job = dict(root=str(root),task_id=tid,pid=pid,cid=cid,sid=sid,account=account,
                   baseline=baseline,deliverables=names,start=start_time,until=start_time+timeout*60+90)
        atomic(folder/"job.json",job)
        proc = subprocess.Popen([sys.executable,str(Path(__file__).resolve()),str(folder)],
                                start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        server.threading.Thread(target=proc.wait,daemon=True).start()
        return reply(dict(status="running",task_id=tid,delivery=delivery))
    except Exception:
        return reply(dict(task_id=tid,status=data["status"],delivery="manual",error="monitor_unavailable_do_not_redispatch"))


def reply(data):
    return {"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False,separators=(",",":"))}]}


if __name__=="__main__":
    monitor(Path(sys.argv[1]))
