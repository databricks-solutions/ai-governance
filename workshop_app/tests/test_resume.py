"""Exercise failed storage, recovery, and notebook evidence restoration offline."""
import io
import json
import unittest
from unittest.mock import MagicMock, patch

from server import store
from server.notebook_results import restore_results


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.memory = store.get()
        self.storage = store.storage_status()
        self.load_failed = store._LOAD_FAILED
        store._LOAD_FAILED = False
        store._MEM.clear()

    def tearDown(self):
        store._MEM.clear()
        store._MEM.update(self.memory)
        store._STORAGE.clear()
        store._STORAGE.update(self.storage)
        store._LOAD_FAILED = self.load_failed

    def test_failed_save_keeps_evidence_and_retry_writes_the_same_record(self):
        client = MagicMock()
        client.files.upload.side_effect = RuntimeError("volume denied")
        with patch.object(store, "get_workspace_client", return_value=client), patch.object(
            store, "_file_path", return_value="/Volumes/test/workshop/state/progress.json"
        ):
            store.set_notes("control_guardrails", "control", "Observed synthetic block")
            self.assertEqual(store.storage_status()["state"], "unavailable")
            self.assertEqual(store.get()["control_guardrails"]["notes"], "Observed synthetic block")
            client.files.upload.side_effect = None
            result = store.retry_persist()
            self.assertEqual(result["state"], "saved")
            self.assertIsNotNone(result["last_saved_at"])
            uploaded = json.loads(client.files.upload.call_args.args[1].getvalue())
            self.assertEqual(uploaded, store.get())

    def test_retry_after_failed_startup_reads_prior_results_without_writing_empty_state(self):
        client = MagicMock()
        client.files.download.return_value.contents = io.BytesIO(json.dumps({
            "control_guardrails": {"status": "done", "outcome": "done", "notes": "Prior evidence"}
        }).encode())
        with patch.object(store, "get_workspace_client", return_value=client), patch.object(
            store, "_file_path", return_value="/Volumes/test/workshop/state/progress.json"
        ):
            self.assertEqual(store.retry_persist()["state"], "loaded")
        client.files.upload.assert_not_called()
        self.assertEqual(store.get()["control_guardrails"]["notes"], "Prior evidence")

    def test_notebook_restore_keeps_confirmation_notes_and_check_evidence(self):
        document = {"execution_route": "notebook", "schema_version": 3, "service": "test.workshop.governed",
                    "pillars": [{"steps": [{"step_id": "guardrail", "outcome": None, "poc": True,
                        "notes": "Logging pending", "checks": {"action": {"ok": True}}}]}]}
        with patch("pathlib.Path.read_text", return_value=json.dumps(document)):
            restored = restore_results("/Volumes/test/workshop/state", {"guardrail": {}},
                                       service="test.workshop.governed")
            self.assertEqual(restored["guardrail"], {"outcome": "poc", "notes": "Logging pending",
                                                     "checks": {"action": {"ok": True}}})
            with self.assertRaisesRegex(ValueError, "belongs to"):
                restore_results("/Volumes/test/workshop/state", {"guardrail": {}}, service="other.schema.service")
        self.assertEqual(store.get(), {})

    def test_edits_after_failed_startup_wait_for_read_then_merge_prior_evidence(self):
        client = MagicMock()
        client.files.download.side_effect = RuntimeError("temporary read failure")
        with patch.object(store, "get_workspace_client", return_value=client), patch.object(
            store, "_file_path", return_value="/Volumes/test/workshop/state/progress.json"
        ):
            store.load()
            store.set_notes("new_activity", "cost", "New evidence from this session")
            client.files.upload.assert_not_called()
            client.files.download.side_effect = None
            client.files.download.return_value.contents = io.BytesIO(json.dumps({
                "prior_activity": {"status": "done", "outcome": "done", "notes": "Saved earlier"}
            }).encode())
            self.assertEqual(store.retry_persist()["state"], "saved")
        saved = json.loads(client.files.upload.call_args.args[1].getvalue())
        self.assertEqual(saved["prior_activity"]["notes"], "Saved earlier")
        self.assertEqual(saved["new_activity"]["notes"], "New evidence from this session")

    def test_notebook_restore_rejects_app_export(self):
        with patch("pathlib.Path.read_text", return_value='{"schema_version":3,"source":"ai-governance-workshop"}'):
            with self.assertRaisesRegex(ValueError, "notebook route"):
                restore_results("/Volumes/test/workshop/state", {}, service="test.workshop.governed")


if __name__ == "__main__":
    unittest.main()
