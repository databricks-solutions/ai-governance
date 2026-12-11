"""Regression checks for report scope, manual confirmation, and the permitted-call probe.

Run: PYTHONPATH=workshop_app .venv/bin/python -m unittest discover -s workshop_app/tests -v
These tests mock workspace boundaries and never make live Databricks calls.
"""
import unittest
from unittest.mock import MagicMock, patch

from server import deep_links, pdf, poc, scope, store, tests_registry
from server.config import get_accelerators, get_steps
from server.routes import workshop


class WorkshopRefreshTests(unittest.TestCase):
    def setUp(self):
        self.persist = patch.object(store, "_persist")
        self.persist.start()
        self.links = patch.object(deep_links, "resolve", return_value="https://example.test/service")
        self.links.start()
        self.old = store.get()
        store._MEM.clear()

    def tearDown(self):
        store._MEM.clear()
        store._MEM.update(self.old)
        self.persist.stop()
        self.links.stop()

    def select(self, accels=(), extensions=()):
        workshop.set_scope(workshop.WorkshopScope(accelerator_ids=list(accels), extension_ids=list(extensions)))

    def test_core_only_does_not_create_unselected_followups(self):
        self.select()
        result = workshop._build_outcomes()
        self.assertEqual(result["accelerators"], [])
        rows = [s for g in result["pillars"] for s in g["steps"]]
        self.assertNotIn("control_mcp_policy", {s["step_id"] for s in rows})
        self.assertEqual(result["summary"]["done"], 0)

    def test_multiple_untouched_tasks_enter_both_report_formats(self):
        groups = get_accelerators()["accelerators"][:2]
        self.select([g["id"] for g in groups])
        outcomes = workshop._build_outcomes()
        self.assertEqual(len(outcomes["accelerators"]), 2)
        for actual, source in zip(outcomes["accelerators"], groups):
            self.assertEqual({s["step_id"] for s in actual["steps"]}, set(source["quickstart_step_ids"]))
        document = poc.build_poc_doc(outcomes, "R&D <pilot>")
        self.assertEqual(len(document["scope_groups"]), 5)
        self.assertIn("R&D <pilot>", poc.render_markdown(document))
        self.assertTrue(pdf.report_pdf(document).startswith(b"%PDF"))

    def test_deselect_preserves_evidence_without_exporting_task(self):
        group = get_accelerators()["accelerators"][0]
        step = group["quickstart_step_ids"][0]
        store.set_notes(step, group["id"], "Owner review still pending")
        self.select([group["id"]])
        self.select()
        self.assertEqual(workshop._build_outcomes()["accelerators"], [])
        self.assertEqual(store.get()[step]["notes"], "Owner review still pending")
        self.select([group["id"]])
        self.assertTrue(workshop._build_outcomes()["accelerators"])

    def test_historical_extensions_survive_and_can_be_selected_explicitly(self):
        store.save("cost_routing_compare", "cost", "failed", {"ok": False})
        self.select(extensions=["use_open_weight_model"])
        rows = [s["step_id"] for g in workshop._build_outcomes()["pillars"] for s in g["steps"]]
        self.assertIn("cost_routing_compare", rows)
        self.assertIn("use_open_weight_model", rows)

    def test_notes_do_not_overwrite_result_or_confirmation(self):
        store.save("control_guardrails", "control", "failed", {"ok": False, "summary": "Retry"})
        store.set_outcome("control_guardrails", "control", outcome="na")
        store.set_notes("control_guardrails", "control", "Feature unavailable; owner: platform team")
        saved = store.get()["control_guardrails"]
        self.assertEqual(saved["status"], "failed")
        self.assertEqual(saved["outcome"], "na")
        self.assertEqual(saved["last_result"]["summary"], "Retry")

    def test_passing_check_requires_explicit_outcome_confirmation(self):
        store.save("control_guardrails", "control", "done", {"ok": True})
        outcomes = workshop._build_outcomes()
        self.assertEqual(outcomes["summary"]["done"], 0)
        row = next(s for g in outcomes["pillars"] for s in g["steps"] if s["step_id"] == "control_guardrails")
        self.assertEqual(row["status"], "awaiting_confirmation")
        document = poc.build_poc_doc(outcomes)
        criteria = next(s for g in document["scope_groups"] for s in g["rows"] if s["okr"] == row["title"])
        self.assertEqual(criteria["status"], "Check passed; outcome awaits confirmation")
        store.set_outcome("control_guardrails", "control", outcome="done")
        self.assertEqual(workshop._build_outcomes()["summary"]["done"], 1)

    def test_invalid_scope_does_not_write(self):
        with self.assertRaises(ValueError):
            scope.validate({"accelerator_ids": ["invented"], "extension_ids": []})
        self.assertEqual(store.get(), {})

    def test_permitted_probe_requires_answer_and_rejects_guardrail_block(self):
        client = MagicMock()
        answered = {"choices": [{"message": {"content": "A gateway controls model access."}, "finish_reason": "stop"}]}
        blocked = {"choices": [{"message": {"content": ""}, "finish_reason": "content_filter"}]}
        with patch.object(tests_registry, "get_workspace_client", return_value=client), patch.object(
            tests_registry, "governed_service_fqn", return_value="sample.workshop.governed"
        ):
            client.api_client.do.return_value = answered
            result = tests_registry.t_governed_completion()
            self.assertTrue(result["ok"])
            self.assertNotEqual(result.get("status"), "action_required")
            self.assertEqual(client.api_client.do.call_args.kwargs["body"]["model"], "sample.workshop.governed")
            client.api_client.do.return_value = blocked
            self.assertEqual(tests_registry.t_governed_completion()["status"], "action_required")

    def test_access_review_includes_inherited_grants_and_does_not_pass_empty_visibility(self):
        client = MagicMock()
        with patch.object(tests_registry, "get_workspace_client", return_value=client), patch.object(
            tests_registry, "governed_service_fqn", return_value="sample.workshop.governed"
        ):
            client.api_client.do.return_value = {"privilege_assignments": [{
                "principal": "account users", "privileges": [{"privilege": "EXECUTE", "inherited_from_name": "sample"}]
            }]}
            result = tests_registry.t_endpoint_acl()
            self.assertEqual(result["status"], "action_required")
            self.assertEqual(result["detail"]["grants"][0]["inherited_from"], ["sample"])
            self.assertIn("effective-permissions", client.api_client.do.call_args.args[1])
            client.api_client.do.return_value = {}
            self.assertEqual(tests_registry.t_endpoint_acl()["status"], "action_required")

    def test_core_schedule_includes_intro_closeout_and_buffer(self):
        steps = [s for g in get_steps()["pillars"] for s in g["steps"]]
        scheduled = sum(s["duration_minutes"] for s in steps if s.get("stage") in ("preparation", "core"))
        self.assertEqual(scheduled + 15 + 10, 120)
        for s in steps:
            for action in ("action", "verify"):
                if s.get(action, {}).get("test"):
                    self.assertIn(s[action]["test"], tests_registry.REGISTRY)

    def test_audit_scan_counts_but_redacts_secret_shapes_before_returning_rows(self):
        secret_shape = "sk-" + "a" * 20
        with patch.object(tests_registry, "fetchall", return_value=[{"request_params": {"prompt": secret_shape}}]):
            result = tests_registry.t_audit_scan()
        self.assertEqual(result["detail"]["suspected_secret_rows"], 1)
        self.assertNotIn(secret_shape, str(result))
        self.assertIn("[REDACTED]", str(result))

    def test_legacy_traffic_is_an_inventory_finding_not_a_failed_workshop_check(self):
        rows = [{"gateway_path": "legacy endpoint", "target": "old-client", "requests": "4"}]
        with patch.object(tests_registry, "fetchall", return_value=rows):
            result = tests_registry.t_endpoint_inventory_v1_v3()
        self.assertTrue(result["ok"])
        self.assertEqual(result["detail"]["legacy_targets"], ["old-client"])
        self.assertNotIn("killswitch", result["summary"])

    def test_available_spend_does_not_assert_budget_coverage(self):
        internal = {"rows": [], "total_usd": 0, "grant_missing": True, "sql": "SELECT 1"}
        with patch.object(tests_registry, "fetchall", return_value=[{"model": "test", "usd": "10"}]), patch.object(
            tests_registry, "_internal_dbu_spend", return_value=internal
        ):
            result = tests_registry.t_budget_status()
        self.assertTrue(result["ok"])
        self.assertNotIn("the budget governs", result["summary"])
        self.assertIn("does not inspect budget", result["summary"])


if __name__ == "__main__":
    unittest.main()
