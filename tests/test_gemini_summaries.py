import json
import unittest
from unittest.mock import patch, Mock
import requests
from overnight_digest import gemini_summaries

ITEMS = [({"title": "Central bank decision"}, "The central bank held its policy rate unchanged. Officials cited persistent inflation. Investors are watching the next data release.")]

class GeminiTests(unittest.TestCase):
    @patch.dict("os.environ", {"GEMINI_API_KEY": "test"})
    @patch("overnight_digest.requests.post")
    def test_valid_response(self, post):
        summary = ("The central bank left its policy rate unchanged as officials continued to monitor persistent inflation. "
                   "The next data release may influence expectations for future policy decisions. "
                   "Investors could therefore remain sensitive to incoming inflation data.")
        response = Mock()
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": json.dumps({"0": summary})}]}}]}
        post.return_value = response
        self.assertEqual(gemini_summaries(ITEMS), {0: summary})
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "test")

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test"})
    @patch("overnight_digest.requests.post", side_effect=requests.Timeout)
    def test_timeout_fallback(self, post):
        self.assertEqual(gemini_summaries(ITEMS), {})

    @patch.dict("os.environ", {"GEMINI_API_KEY": ""})
    @patch("overnight_digest.requests.post")
    def test_missing_key(self, post):
        self.assertEqual(gemini_summaries(ITEMS), {})
        post.assert_not_called()
