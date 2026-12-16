import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import dock_async as d
import mcp_server as m


class MonitorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name).resolve()
        self.folder = self.state/"completions"/"T1"
        self.folder.mkdir(parents=True)
        self.root = self.state/"src"
        self.path = self.root/".gemini-task"/"T1"/"result.md"
        self.path.parent.mkdir(parents=True)
        self.path.write_text("good\nDONE\n")
        self.source = self.root/"a"
        self.source.write_text("before")
        self.job = dict(task_id="T1",pid=123,cid="C",sid="",root=str(self.root),
                        start=time.time(),until=time.time()-1,baseline=d.snapshot(self.root))
        d.atomic(self.folder/"job.json",self.job)
        self.meta = dict(task_id="T1",pid=123,conv_id="C",result_path=str(self.path),status="done")
        self.record = self.state/"tasks"/"T1-123.json"
        self.record.parent.mkdir()

    def result(self):
        d.atomic(self.record,self.meta)
        d.monitor(self.folder)
        return d.read(self.folder/"receipt.json")

    def test_success_and_retrieve(self):
        r=self.result()
        self.assertEqual(r["changed_count"],0)
        with patch.object(m,"STATE_DIR",self.state):
            response=m.handle_request(dict(id=1,method="tools/call",params=dict(name="status",arguments=dict(task_id="T1",receipt=True))))
            self.assertEqual(json.loads(response["result"]["content"][0]["text"]),r)

    def test_no_done(self):
        self.path.write_text("partial")
        self.assertEqual(self.result()["status"],"review")

    def test_partial_done(self):
        self.path.write_text("状态: blocked\nDONE")
        self.assertEqual(self.result()["status"],"review")

    def test_truncated(self):
        self.path.write_text("测"*1201+"\nDONE")
        self.assertTrue(self.result()["result_truncated"])

    def test_changed(self):
        self.source.write_text("after")
        self.assertEqual(self.result()["changed_files"],["a"])

    def test_symlink_result(self):
        self.path.unlink()
        self.path.symlink_to(self.source)
        self.assertEqual(self.result()["error"],"invalid_result_path")

    def test_wrong_conversation(self):
        self.meta["conv_id"]="X"
        self.assertEqual(self.result()["error"],"conversation_mismatch")

    def test_wrong_pid(self):
        self.meta["pid"]=999
        self.assertEqual(self.result()["error"],"identity_mismatch")

    def test_timeout(self):
        self.meta["status"]="running"
        self.assertEqual(self.result()["status"],"timeout")

    def test_attention(self):
        self.meta.update(status="failed",exit_code=17)
        self.assertEqual(self.result()["status"],"attention")

    def test_duplicate(self):
        self.job["sid"]="self"
        result={"status":"done","result":"untrusted text"}
        ack=json.dumps(dict(result=dict(status="accepted",receipt=dict(orcaSessionId="self",requestId="A"))))
        with patch.dict(os.environ,ORCA_CLI_COMMAND="orca"),patch.object(d,"session",return_value="self"),patch.object(d,"command",return_value=ack) as send:
            d.notify(self.folder,self.job,result)
            d.notify(self.folder,self.job,result)
            send.assert_called_once()
            self.assertNotIn("untrusted text",str(send.call_args))

    def test_wrong_session(self):
        self.job["sid"]="other"
        with patch.object(d,"session",return_value="self"),self.assertRaises(ValueError):
            d.notify(self.folder,self.job,{"status":"done"})

    def test_no_delivery_without_session(self):
        with patch.dict(os.environ,{},clear=True),self.assertRaises(ValueError):
            d.preflight("cli",self.root,"","orca",self.state)

    def test_recover_completed_without_alert(self):
        d.atomic(self.record,self.meta)
        with patch.object(d,"notify") as alert:
            self.assertEqual(d.collect(self.state,"T1")["status"],"done")
            alert.assert_not_called()

    def test_local_does_not_send(self):
        with patch.object(d,"command") as send:
            self.result()
            send.assert_not_called()

    def test_refuse_missing_mount(self):
        with patch.object(d,"command",side_effect=["ok",'{"ok":false}']),self.assertRaises(ValueError):
            d.preflight("cli",self.root,"","local",self.state)

    def deliver(self, *names):
        self.job["deliverables"]=list(names)
        d.atomic(self.folder/"job.json",self.job)
        return self.result()

    def test_static_without_execution(self):
        (self.root/"a.py").write_text("raise RuntimeError('do not run')")
        (self.root/"data.json").write_text('{"ok":true}')
        r=self.deliver("a.py","data.json")
        self.assertEqual(r["status"],"done")
        self.assertIn("py_syntax",r["checks"])
        self.assertIn("json_syntax",r["checks"])

    def test_bad_python(self):
        (self.root/"a.py").write_text("return 1")
        self.assertEqual(self.deliver("a.py")["line"],1)

    def test_bad_json(self):
        (self.root/"a.json").write_text('{"a":NaN}')
        self.assertEqual(self.deliver("a.json")["status"],"review")

    def test_unexpected_change(self):
        self.source.write_text("after")
        (self.root/"ok").write_text("ok")
        self.assertEqual(self.deliver("ok")["unexpected"],["a"])

    def test_missing_file(self):
        self.assertEqual(self.deliver("missing")["missing"],["missing"])

    def test_empty_file(self):
        self.source.write_text("")
        self.assertEqual(self.deliver("a")["status"],"review")

    def test_no_change(self):
        self.assertEqual(self.deliver("a")["status"],"review")

    def test_paths_and_modes(self):
        (self.root/"alias").symlink_to(self.source)
        for path in ["../a","/tmp/a",".git/a",".gemini-task/a","alias",".","a/../b"]:
            with self.assertRaises(ValueError):
                d.outputs(self.root,dict(deliverables=[path]))
        with self.assertRaises(ValueError):
            d.outputs(self.root,dict(deliverables=["a"],verify_unchanged=True))
        self.assertEqual(d.outputs(self.root,dict(deliverables=["a"])),["a"])

    def test_no_silent_unverified_dispatch(self):
        req=dict(id=1,method="tools/call",params=dict(name="dispatch",arguments=dict(deliverables=["a"])))
        with patch.object(m,"_run_dispatch") as run:
            self.assertTrue(m.handle_request(req)["result"]["isError"])
            run.assert_not_called()

    def test_unexpected_link(self):
        self.source.write_text("after")
        (self.root/"extra").symlink_to(self.root, target_is_directory=True)
        self.assertEqual(self.deliver("a")["unexpected"], ["extra"])

    def test_delivered_link_needs_review(self):
        (self.root/"out.py").symlink_to(self.source)
        self.assertEqual(self.deliver("out.py")["status"], "review")
