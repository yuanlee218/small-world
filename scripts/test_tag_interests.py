"""Contract and failure tests; no test contacts OpenRouter."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import unittest
from unittest.mock import Mock, patch

import requests

import tag_interests as demo


class InterestTaggingTests(unittest.TestCase):
    def setUp(self):
        self.post = patch.object(demo.requests, "post").start()
        self.addCleanup(patch.stopall)
        self.response = self.post.return_value
        self.response.json.return_value = {
            "id": "mock-request", "model": "test-model",
            "choices": [{
                "finish_reason": "stop",
                "message": {"content": '{"tags": ["film camera repair", "sourdough baking"]}'},
            }],
        }

    def test_returns_actual_response_and_input_for_pr_evidence(self):
        result = demo.tag_interests(demo.EXAMPLE_TEXT, "test-key")
        self.assertEqual(result["input"], demo.EXAMPLE_TEXT)
        self.assertEqual(result["output"]["tags"], ["film camera repair", "sourdough baking"])
        self.assertEqual(result["served_model"], "test-model")
        self.assertEqual(result["request_id"], "mock-request")
        self.assertNotIn("test-key", json.dumps(result))
        self.assertEqual(self.post.call_args.kwargs["json"]["messages"][-1]["content"], demo.EXAMPLE_TEXT)

    def test_invalid_input_or_configuration_never_calls_api(self):
        for text, key, model in [
            (" ", "key", "model"), ("a" * 2001, "key", "model"),
            ("I like jazz.", "", "model"), ("I like jazz.", "key", " "),
        ]:
            with self.subTest(text=text[:20], model=model):
                with self.assertRaises(demo.TaggingError):
                    demo.tag_interests(text, key, model)
        self.post.assert_not_called()

    def test_timeout_has_actionable_error(self):
        self.post.side_effect = requests.Timeout()
        with self.assertRaisesRegex(demo.TaggingError, "timed out"):
            demo.tag_interests("I like jazz.", "key")

    def test_http_errors_do_not_echo_provider_body_or_credentials(self):
        for status in [401, 402, 403, 429, 503]:
            with self.subTest(status=status):
                response = Mock(status_code=status)
                self.response.raise_for_status.side_effect = requests.HTTPError(
                    "private provider details", response=response,
                )
                with self.assertRaises(demo.TaggingError) as caught:
                    demo.tag_interests("I like jazz.", "test-secret")
                self.assertIn(str(status), str(caught.exception))
                self.assertNotIn("private provider details", str(caught.exception))
                self.assertNotIn("test-secret", str(caught.exception))

    def test_invalid_api_envelopes_are_rejected(self):
        for data in [None, {}, {"choices": []}, {"choices": [None]},
                     {"choices": [{"finish_reason": "stop", "message": {"content": "not JSON"}}]}]:
            with self.subTest(data=data):
                self.response.json.return_value = data
                with self.assertRaises(demo.TaggingError):
                    demo.tag_interests("I like jazz.", "key")

    def test_truncated_answer_is_not_accepted(self):
        self.response.json.return_value["choices"][0]["finish_reason"] = "length"
        with self.assertRaisesRegex(demo.TaggingError, "complete answer"):
            demo.tag_interests("I like jazz.", "key")

    def test_invalid_tags_are_rejected(self):
        for output in [[], {"tags": "jazz"}, {"tags": [1]}, {"tags": [" "]},
                       {"tags": ["jazz", " Jazz "]}, {"tags": ["a" * 81]},
                       {"tags": list("abcdef")}, {"tags": [], "extra": True}]:
            with self.subTest(output=output):
                with self.assertRaises(demo.TaggingError):
                    demo.validate_output(output)

    def test_no_interests_can_return_empty_tags(self):
        self.response.json.return_value["choices"][0]["message"]["content"] = '{"tags": []}'
        self.assertEqual(demo.tag_interests("No hobbies to share.", "key")["output"], {"tags": []})

    def test_private_key_prompt_and_printable_evidence(self):
        stdout = io.StringIO()
        with patch.object(demo.getpass, "getpass", return_value="test-secret"), redirect_stdout(stdout):
            self.assertEqual(demo.main(["--prompt-key", "--model", "test-model"]), 0)
        self.assertEqual(json.loads(stdout.getvalue())["input"], demo.EXAMPLE_TEXT)
        self.assertNotIn("test-secret", stdout.getvalue())

    def test_missing_key_exits_with_instructions_and_no_api_call(self):
        stderr = io.StringIO()
        with patch.dict(demo.os.environ, {}, clear=True), redirect_stderr(stderr):
            self.assertEqual(demo.main([]), 1)
        self.assertIn("--prompt-key", stderr.getvalue())
        self.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
