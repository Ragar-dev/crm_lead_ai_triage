# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).
import json

from odoo.exceptions import UserError

from ..models.ai_provider import AiCompletionError
from .common import CrmLeadAiTriageCommon


class TestSuggestion(CrmLeadAiTriageCommon):
    # Not created in setUp on purpose: the end-to-end tests below search
    # ai.request.log by (res_model, res_id) after calling the button, and a
    # pre-existing dummy log for the same lead would make that search
    # ambiguous. Unit tests that need a log call this explicitly instead.
    def _create_request_log(self, **overrides):
        vals = {
            "provider_id": self.provider.id,
            "model": self.provider.model,
            "res_model": "crm.lead",
            "res_id": self.lead.id,
            "state": "success",
        }
        vals.update(overrides)
        return self.env["ai.request.log"].create(vals)

    def test_create_from_completion_matches_tags(self):
        self.request_log = self._create_request_log()
        suggestion = self.env["crm.lead.ai.suggestion"].create_from_completion(
            self.lead, self.request_log, json.dumps(self._valid_payload())
        )
        self.assertEqual(suggestion.state, "pending")
        self.assertEqual(suggestion.ai_score, 80)
        self.assertEqual(suggestion.suggested_tag_ids, self.tag_fintech)
        self.assertFalse(suggestion.unmatched_tag_names)
        self.assertFalse(suggestion.auto_applied_score)

    def test_accept_applies_tags_and_score_to_lead(self):
        self.request_log = self._create_request_log()
        suggestion = self.env["crm.lead.ai.suggestion"].create_from_completion(
            self.lead, self.request_log, json.dumps(self._valid_payload())
        )
        self.assertEqual(self.lead.ai_score, 0)
        self.assertNotIn(self.tag_fintech, self.lead.tag_ids)

        suggestion.action_accept()

        self.assertEqual(suggestion.state, "accepted")
        self.assertEqual(self.lead.ai_score, 80)
        self.assertIn(self.tag_fintech, self.lead.tag_ids)

    def test_discard_does_not_touch_the_lead(self):
        self.request_log = self._create_request_log()
        suggestion = self.env["crm.lead.ai.suggestion"].create_from_completion(
            self.lead, self.request_log, json.dumps(self._valid_payload())
        )
        suggestion.action_discard()
        self.assertEqual(suggestion.state, "discarded")
        self.assertEqual(self.lead.ai_score, 0)
        self.assertNotIn(self.tag_fintech, self.lead.tag_ids)

    def test_auto_apply_threshold_writes_score_but_never_tags(self):
        self.request_log = self._create_request_log()
        self.provider.auto_apply_score_threshold = 50
        suggestion = self.env["crm.lead.ai.suggestion"].create_from_completion(
            self.lead, self.request_log, json.dumps(self._valid_payload(score=80))
        )
        # Score auto-applied without any acceptance action:
        self.assertTrue(suggestion.auto_applied_score)
        self.assertEqual(self.lead.ai_score, 80)
        # Tags are NEVER auto-applied, even though they were matched and
        # the threshold was met — this is the prompt-injection mitigation.
        self.assertNotIn(self.tag_fintech, self.lead.tag_ids)
        self.assertEqual(suggestion.state, "pending")

    def test_auto_apply_below_threshold_does_nothing(self):
        self.request_log = self._create_request_log()
        self.provider.auto_apply_score_threshold = 90
        suggestion = self.env["crm.lead.ai.suggestion"].create_from_completion(
            self.lead, self.request_log, json.dumps(self._valid_payload(score=80))
        )
        self.assertFalse(suggestion.auto_applied_score)
        self.assertEqual(self.lead.ai_score, 0)

    def test_reprocessing_accumulates_history(self):
        Suggestion = self.env["crm.lead.ai.suggestion"]
        first_log = self._create_request_log()
        Suggestion.create_from_completion(
            self.lead, first_log, json.dumps(self._valid_payload())
        )
        second_log = self._create_request_log()
        Suggestion.create_from_completion(
            self.lead, second_log, json.dumps(self._valid_payload(score=40))
        )
        self.assertEqual(len(self.lead.ai_suggestion_ids), 2)

    def test_end_to_end_success_via_lead_button(self):
        # Dedicated lead: _log_ai_request commits on its own cursor so the
        # log survives the test's rollback — reusing the shared self.lead
        # across these end-to-end tests would leave committed logs behind
        # that later tests' searches could pick up.
        lead = self.env["crm.lead"].create({"name": "E2E Success Lead"})
        self._mock_request(
            return_value=self._completion_result(
                content=json.dumps(self._valid_payload())
            )
        )
        lead.action_ai_triage_analyze()
        self.assertEqual(lead.ai_suggestion_count, 1)
        log = self.env["ai.request.log"].search(
            [("res_model", "=", "crm.lead"), ("res_id", "=", lead.id)]
        )
        self.assertEqual(log.state, "success")

    def test_end_to_end_invalid_response_creates_no_suggestion(self):
        lead = self.env["crm.lead"].create({"name": "E2E Invalid Lead"})
        self._mock_request(
            return_value=self._completion_result(content="{not valid json")
        )
        self._assert_user_error(lead.action_ai_triage_analyze)
        self.assertEqual(lead.ai_suggestion_count, 0)
        log = self.env["ai.request.log"].search(
            [("res_model", "=", "crm.lead"), ("res_id", "=", lead.id)]
        )
        self.assertEqual(log.state, "invalid")

    def test_end_to_end_provider_failure_leaves_lead_untouched(self):
        lead = self.env["crm.lead"].create({"name": "E2E Failure Lead"})
        self._mock_sleep()
        self._mock_request(side_effect=AiCompletionError("boom", retryable=False))
        self._assert_user_error(lead.action_ai_triage_analyze)
        self.assertEqual(lead.ai_suggestion_count, 0)
        self.assertEqual(lead.ai_score, 0)
        log = self.env["ai.request.log"].search(
            [("res_model", "=", "crm.lead"), ("res_id", "=", lead.id)]
        )
        self.assertEqual(log.state, "error")

    def test_no_provider_configured_raises_clear_error(self):
        other_company = self.env["res.company"].create({"name": "Other Co"})
        other_lead = self.env["crm.lead"].create(
            {"name": "Other Lead", "company_id": other_company.id}
        )
        with self.assertRaises(UserError):
            other_lead.with_company(other_company).action_ai_triage_analyze()
