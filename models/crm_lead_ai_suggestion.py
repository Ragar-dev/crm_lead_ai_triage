# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

import json

from odoo import _, api, fields, models

MAX_SUMMARY_LEN = 300
MAX_INTENT_REASON_LEN = 200
MAX_TAGS = 10
ALLOWED_INTENTS = ("high", "medium", "low", "unclear")
REQUIRED_KEYS = frozenset(
    {
        "summary",
        "detected_language",
        "industry",
        "intent",
        "intent_reason",
        "suggested_tags",
        "score",
    }
)

# Sent as response_format.json_schema.schema to providers that support
# structured output (OpenAI). Providers that don't (plain Ollama "format":
# "json") still get validated against this by _parse_llm_payload below —
# the model is never trusted, see DESIGN.md section 3.
RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": sorted(REQUIRED_KEYS),
    "properties": {
        "summary": {"type": "string", "maxLength": MAX_SUMMARY_LEN},
        "detected_language": {"type": "string"},
        "industry": {"type": "string"},
        "intent": {"type": "string", "enum": list(ALLOWED_INTENTS)},
        "intent_reason": {"type": "string", "maxLength": MAX_INTENT_REASON_LEN},
        "suggested_tags": {"type": "array", "items": {"type": "string"}},
        "score": {"type": "integer", "minimum": 0, "maximum": 100},
    },
}


class InvalidLlmPayload(ValueError):
    """Raised when the model's JSON output fails schema validation.

    Kept distinct from a plain ValueError so callers can tell "the provider
    call failed" (ai.request.log state=error) apart from "the provider
    answered but the payload doesn't validate" (state=invalid) — see
    DESIGN.md section 3 and 8.
    """


class CrmLeadAiSuggestion(models.Model):
    _name = "crm.lead.ai.suggestion"
    _description = "CRM Lead AI Triage Suggestion"
    _order = "create_date desc"

    lead_id = fields.Many2one("crm.lead", required=True, index=True, ondelete="cascade")
    request_log_id = fields.Many2one("ai.request.log", ondelete="set null")
    state = fields.Selection(
        selection=[
            ("pending", "Pending Review"),
            ("accepted", "Accepted"),
            ("discarded", "Discarded"),
        ],
        default="pending",
        required=True,
    )

    summary = fields.Text()
    detected_language = fields.Char()
    industry = fields.Char()
    intent = fields.Selection(
        selection=[
            ("high", "High"),
            ("medium", "Medium"),
            ("low", "Low"),
            ("unclear", "Unclear"),
        ]
    )
    intent_reason = fields.Char()
    ai_score = fields.Integer(
        string="AI Score",
        help="Suggested by the AI model, 0-100. Kept separate from "
        "Probability, which is Odoo's own predictive lead scoring — see "
        "README.",
    )
    suggested_tag_ids = fields.Many2many(
        "crm.tag",
        string="Suggested Tags",
        help="Only tags that already exist in crm.tag. The module never "
        "creates new tags from model output — see DESIGN.md section 4.",
    )
    unmatched_tag_names = fields.Char(
        help="Tag names proposed by the model that don't match any "
        "existing crm.tag. Shown for information only; never turned into "
        "real tags or applied to the lead."
    )
    auto_applied_score = fields.Boolean(
        help="Whether ai_score was written to the lead automatically "
        "because it met the provider's auto-apply threshold. Tags are "
        "never auto-applied, regardless of this flag."
    )

    @api.model
    def get_response_schema(self):
        return RESPONSE_SCHEMA

    @api.model
    def _parse_llm_payload(self, content):
        """Strictly validate the model's raw JSON string.

        Never trust the model: wrong types, out-of-range values, invented
        enum members or unexpected keys all raise InvalidLlmPayload instead
        of silently coercing data.
        """
        try:
            data = json.loads(content)
        except (TypeError, ValueError) as exc:
            raise InvalidLlmPayload(_("The AI response is not valid JSON.")) from exc

        if not isinstance(data, dict):
            raise InvalidLlmPayload(_("The AI response is not a JSON object."))

        extra_keys = set(data) - REQUIRED_KEYS
        if extra_keys:
            raise InvalidLlmPayload(
                _(
                    "The AI response contains unexpected fields: %s",
                    ", ".join(sorted(extra_keys)),
                )
            )
        missing_keys = REQUIRED_KEYS - set(data)
        if missing_keys:
            raise InvalidLlmPayload(
                _(
                    "The AI response is missing required fields: %s",
                    ", ".join(sorted(missing_keys)),
                )
            )

        summary = data["summary"]
        if (
            not isinstance(summary, str)
            or not summary.strip()
            or len(summary) > MAX_SUMMARY_LEN
        ):
            raise InvalidLlmPayload(_("Invalid 'summary' field."))

        detected_language = data["detected_language"]
        if (
            not isinstance(detected_language, str)
            or not 2 <= len(detected_language.strip()) <= 5
        ):
            raise InvalidLlmPayload(_("Invalid 'detected_language' field."))

        industry = data["industry"]
        if not isinstance(industry, str) or len(industry) > 120:
            raise InvalidLlmPayload(_("Invalid 'industry' field."))

        intent = data["intent"]
        if intent not in ALLOWED_INTENTS:
            raise InvalidLlmPayload(_("Invalid 'intent' field: %s", intent))

        intent_reason = data["intent_reason"]
        if (
            not isinstance(intent_reason, str)
            or len(intent_reason) > MAX_INTENT_REASON_LEN
        ):
            raise InvalidLlmPayload(_("Invalid 'intent_reason' field."))

        suggested_tags = data["suggested_tags"]
        if (
            not isinstance(suggested_tags, list)
            or len(suggested_tags) > MAX_TAGS
            or not all(isinstance(tag, str) for tag in suggested_tags)
        ):
            raise InvalidLlmPayload(_("Invalid 'suggested_tags' field."))

        score = data["score"]
        if (
            isinstance(score, bool)
            or not isinstance(score, int)
            or not 0 <= score <= 100
        ):
            raise InvalidLlmPayload(_("Invalid 'score' field."))

        return {
            "summary": summary.strip(),
            "detected_language": detected_language.strip().lower(),
            "industry": industry.strip(),
            "intent": intent,
            "intent_reason": intent_reason.strip(),
            "suggested_tags": [tag.strip() for tag in suggested_tags if tag.strip()],
            "score": score,
        }

    @api.model
    def _match_tags(self, names):
        """Cross-check model-suggested tag names against existing crm.tag.

        Returns (matched_tag_ids, unmatched_names). Never creates tags —
        the worst a prompt injection can achieve here is proposing a tag
        name that happens to already exist.
        """
        tags = self.env["crm.tag"].search([])
        by_name = {tag.name.strip().lower(): tag for tag in tags}
        matched_ids, unmatched = [], []
        for name in names:
            tag = by_name.get(name.strip().lower())
            if tag:
                matched_ids.append(tag.id)
            else:
                unmatched.append(name)
        return matched_ids, unmatched

    @api.model
    def create_from_completion(self, lead, request_log, content):
        """Validate an LLM response and create the resulting suggestion.

        Raises InvalidLlmPayload if the response doesn't validate — the
        caller is responsible for turning that into an ai.request.log
        entry with state='invalid' and NOT creating a suggestion.
        """
        data = self._parse_llm_payload(content)
        return self._create_from_parsed_data(lead, request_log, data)

    @api.model
    def _create_from_parsed_data(self, lead, request_log, data):
        """Create a suggestion from already-validated data.

        Split out from create_from_completion so callers that must decide
        the ai.request.log's final state *before* writing it (see
        crm_lead._log_ai_request) can validate once and reuse the result,
        instead of parsing the same JSON twice.
        """
        tag_ids, unmatched = self._match_tags(data["suggested_tags"])
        suggestion = self.create(
            {
                "lead_id": lead.id,
                "request_log_id": request_log.id,
                "summary": data["summary"],
                "detected_language": data["detected_language"],
                "industry": data["industry"],
                "intent": data["intent"],
                "intent_reason": data["intent_reason"],
                "suggested_tag_ids": [(6, 0, tag_ids)],
                "unmatched_tag_names": ", ".join(unmatched),
                "ai_score": data["score"],
            }
        )
        threshold = request_log.provider_id.auto_apply_score_threshold
        if threshold and data["score"] >= threshold:
            suggestion._auto_apply_score()
        return suggestion

    def _auto_apply_score(self):
        """Write ai_score straight to the lead. Tags are never included —
        see DESIGN.md section 4.3: this is the prompt-injection mitigation.
        """
        self.ensure_one()
        self.lead_id.ai_score = self.ai_score
        self.auto_applied_score = True

    def action_accept(self):
        for suggestion in self:
            if suggestion.suggested_tag_ids:
                suggestion.lead_id.tag_ids = [
                    (4, tag.id) for tag in suggestion.suggested_tag_ids
                ]
            if not suggestion.auto_applied_score:
                suggestion.lead_id.ai_score = suggestion.ai_score
            suggestion.state = "accepted"

    def action_discard(self):
        self.write({"state": "discarded"})
