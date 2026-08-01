# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).
import contextlib
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

_REQUEST_TARGET = (
    "odoo.addons.crm_lead_ai_triage.models.ai_provider"
    ".AiProvider._openai_compatible_request"
)
_SLEEP_TARGET = "odoo.addons.crm_lead_ai_triage.models.ai_provider.AiProvider._sleep"


class CrmLeadAiTriageCommon(TransactionCase):
    """Base fixture for all module tests.

    No test in this module ever calls requests.post: every test that
    exercises the provider patches _openai_compatible_request (the method
    that would do the real HTTP call) so the retry/backoff loop above it
    runs for real while nothing touches the network.
    """

    def setUp(self):
        super().setUp()
        # crm_lead._log_ai_request opens a genuinely separate DB connection
        # in production and commits on it immediately, so ai.request.log
        # entries survive a transaction that later gets rolled back (see
        # that method's docstring). TransactionCase keeps every test
        # fixture (provider, lead...) in one uncommitted transaction that a
        # real second connection can't see, so this reuses the test's own
        # cursor instead — api.Environment() requires a real BaseCursor
        # instance, so it can't be a lightweight wrapper. TransactionCase
        # also patches this cursor's .commit()/.rollback() to raise (a
        # guard protecting its own rollback-based isolation); both are
        # re-patched to no-ops here so _log_ai_request's real commit() call
        # is exercised without either problem.
        patch.object(
            type(self.env.registry),
            "cursor",
            return_value=contextlib.nullcontext(self.env.cr),
        ).start()
        patch.object(self.env.cr, "commit", lambda: None).start()
        patch.object(self.env.cr, "rollback", lambda: None).start()
        self.addCleanup(patch.stopall)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tag_fintech = cls.env["crm.tag"].create({"name": "Fintech"})
        cls.provider = cls.env["ai.provider"].create(
            {
                "name": "Test Provider",
                "code": "openai_compatible",
                "base_url": "https://example.invalid/v1",
                "api_key": "test-key",
                "model": "test-model",
                "timeout": 5.0,
                "max_retries": 2,
                "price_per_1k_input": 0.01,
                "price_per_1k_output": 0.02,
            }
        )
        cls.lead = cls.env["crm.lead"].create(
            {
                "name": "Test Lead",
                "contact_name": "Jane Doe",
                "email_from": "jane@example.com",
                "partner_name": "Acme Bank",
                "description": "<p>We need 500 licenses ASAP for our bank "
                "branch rollout.</p>",
            }
        )

    @staticmethod
    def _valid_payload(**overrides):
        data = {
            "summary": "Bank interested in 500 licenses for a branch rollout.",
            "detected_language": "en",
            "industry": "Banking",
            "intent": "high",
            "intent_reason": "Explicit quantity and urgency mentioned.",
            "suggested_tags": ["Fintech"],
            "score": 80,
        }
        data.update(overrides)
        return data

    @classmethod
    def _completion_result(cls, **overrides):
        result = {"content": "{}", "input_tokens": 10, "output_tokens": 20}
        result.update(overrides)
        return result

    def _mock_request(self, side_effect=None, return_value=None):
        patcher = patch(
            _REQUEST_TARGET, side_effect=side_effect, return_value=return_value
        )
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def _mock_sleep(self):
        patcher = patch(_SLEEP_TARGET)
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def _assert_user_error(self, func):
        """Assert func() raises UserError, without going through Odoo's
        assertRaises override.

        That override wraps its body in a savepoint it rolls back once the
        expected exception fires — it exists to mimic how Odoo's request
        dispatcher rolls back a whole request on an uncaught UserError.
        That's precisely the behavior _log_ai_request's separate-cursor
        commit is designed to survive in production; asserting through it
        here would undo the very thing under test. A plain try/except
        carries no such side effect.
        """
        try:
            func()
        except UserError:
            return
        self.fail("Expected UserError to be raised")
