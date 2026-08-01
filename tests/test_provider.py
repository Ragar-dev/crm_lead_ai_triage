# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).
import json

from ..models.ai_provider import AiCompletionError
from .common import CrmLeadAiTriageCommon


class TestProvider(CrmLeadAiTriageCommon):
    def test_success_first_attempt(self):
        content = json.dumps(self._valid_payload())
        self._mock_request(
            return_value=self._completion_result(
                content=content, input_tokens=15, output_tokens=25
            )
        )
        result = self.provider.get_completion([], {})
        self.assertEqual(result["content"], content)
        self.assertEqual(result["attempt_count"], 1)
        self.assertEqual(result["input_tokens"], 15)
        self.assertEqual(result["output_tokens"], 25)
        self.assertGreaterEqual(result["duration_ms"], 0)

    def test_retries_then_success(self):
        self._mock_sleep()
        request = self._mock_request(
            side_effect=[
                AiCompletionError("temporary glitch", retryable=True),
                self._completion_result(),
            ]
        )
        result = self.provider.get_completion([], {})
        self.assertEqual(result["attempt_count"], 2)
        self.assertEqual(request.call_count, 2)

    def test_exhausts_retries_then_raises_cleanly(self):
        sleep = self._mock_sleep()
        # max_retries = 2 => 3 total attempts, all fail.
        request = self._mock_request(
            side_effect=[
                AiCompletionError("down", retryable=True),
                AiCompletionError("down", retryable=True),
                AiCompletionError("down", retryable=True),
            ]
        )
        with self.assertRaises(AiCompletionError):
            self.provider.get_completion([], {})
        self.assertEqual(request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_401_is_never_retried(self):
        sleep = self._mock_sleep()
        request = self._mock_request(
            side_effect=AiCompletionError("bad key", retryable=False, status_code=401)
        )
        with self.assertRaises(AiCompletionError):
            self.provider.get_completion([], {})
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    def test_retry_after_header_is_respected(self):
        sleep = self._mock_sleep()
        self._mock_request(
            side_effect=[
                AiCompletionError(
                    "rate limited",
                    retryable=True,
                    status_code=429,
                    retry_after=2.5,
                ),
                self._completion_result(),
            ]
        )
        self.provider.get_completion([], {})
        sleep.assert_called_once_with(2.5)

    def test_compute_cost(self):
        cost = self.provider.compute_cost(1000, 2000)
        self.assertAlmostEqual(cost, 0.01 * 1 + 0.02 * 2)

    def test_parse_retry_after(self):
        parse = self.provider._parse_retry_after
        self.assertEqual(parse("3"), 3.0)
        self.assertIsNone(parse(""))
        self.assertIsNone(parse(None))
        self.assertIsNone(parse("not-a-number"))
