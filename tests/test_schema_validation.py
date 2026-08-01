# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).
import json

from ..models.crm_lead_ai_suggestion import InvalidLlmPayload
from .common import CrmLeadAiTriageCommon


class TestSchemaValidation(CrmLeadAiTriageCommon):
    def setUp(self):
        super().setUp()
        self.Suggestion = self.env["crm.lead.ai.suggestion"]

    def test_valid_payload_parses(self):
        data = self.Suggestion._parse_llm_payload(json.dumps(self._valid_payload()))
        self.assertEqual(data["intent"], "high")
        self.assertEqual(data["score"], 80)
        self.assertEqual(data["detected_language"], "en")

    def test_malformed_json_is_rejected(self):
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload("{not json")

    def test_non_object_json_is_rejected(self):
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(["a", "list"]))

    def test_missing_required_field_is_rejected(self):
        payload = self._valid_payload()
        del payload["score"]
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_unexpected_extra_field_is_rejected(self):
        payload = self._valid_payload()
        payload["unexpected_field"] = "should not be here"
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_invented_intent_enum_is_rejected(self):
        payload = self._valid_payload(intent="extremely_high")
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_score_out_of_range_is_rejected(self):
        payload = self._valid_payload(score=150)
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_score_as_boolean_is_rejected(self):
        # bool is a subclass of int in Python; True/False must not slip
        # through as 1/0.
        payload = self._valid_payload(score=True)
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_summary_too_long_is_rejected(self):
        payload = self._valid_payload(summary="x" * 301)
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_suggested_tags_wrong_type_is_rejected(self):
        payload = self._valid_payload(suggested_tags="Fintech")
        with self.assertRaises(InvalidLlmPayload):
            self.Suggestion._parse_llm_payload(json.dumps(payload))

    def test_matched_tags_are_linked_and_unmatched_are_not_created(self):
        tag_count_before = self.env["crm.tag"].search_count([])
        matched_ids, unmatched = self.Suggestion._match_tags(
            ["Fintech", "Nonexistent Tag"]
        )
        self.assertEqual(matched_ids, [self.tag_fintech.id])
        self.assertEqual(unmatched, ["Nonexistent Tag"])
        self.assertEqual(self.env["crm.tag"].search_count([]), tag_count_before)
