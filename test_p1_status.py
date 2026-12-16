import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import mcp_server as m


class WaitStatusTests(unittest.TestCase):
    def call(self, **options):
        req = {"id": 1, "method": "tools/call", "params": {"name": "status",
               "arguments": {"task_id": "T1", "compact": True, **options}}}
        return json.loads(m.handle_request(req)["result"]["content"][0]["text"])

    def test_wait_then_done(self):
        with patch.object(m, "_find_task_by_id", side_effect=[
                {"status":"queued"}, {"status":"running"}, {"status":"done"}]), patch.object(m.time,"sleep") as sleep:
            self.assertEqual(self.call(wait_seconds=10)["status"], "done")
            self.assertEqual(sleep.call_count, 2)

    def test_attention_returns_immediately(self):
        with patch.object(m, "_find_task_by_id", return_value={"status":"running","app_state":"needs_attention"}), patch.object(m.time,"sleep") as sleep:
            self.assertTrue(self.call(wait_seconds=60)["needs_attention"])
            sleep.assert_not_called()

    def test_timeout_defers_partial(self):
        with patch.object(m, "_find_task_by_id", return_value={"status":"running"}), patch.object(m,"_result_fields") as read:
            result = self.call(wait_seconds=0.01)
            self.assertTrue(result["result_deferred"])
            read.assert_not_called()

    def test_compact_and_full(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"result.md"
            p.write_text("测"*1800+"\nDONE")
            with patch.object(m,"_find_task_by_id",return_value={"status":"done","result_path":str(p)}):
                compact = self.call()
                self.assertEqual(len(compact["result"]), 600)
                self.assertTrue(compact["result_truncated"])
                self.assertEqual(self.call(full_result=True)["result"], p.read_text())
                self.assertEqual(len(self.call(compact=False)["result"]),1600)

    def test_failed_preserves_error(self):
        with patch.object(m,"_find_task_by_id",return_value={"status":"failed","error":"stopped","exit_code":17}):
            result = self.call(wait_seconds=145)
            self.assertEqual(result["error"], "stopped")
            self.assertEqual(result["exit_code"], 17)
            self.assertTrue(result["needs_attention"])
