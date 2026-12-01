import json
import unittest
from unittest.mock import patch

from overnight_digest import gemini_summaries, render, window

STORY = {
    "category": "Macro and central banks",
    "title": "Central bank decision",
    "summary": "Officials cited persistent inflation.",
    "description": "The central bank held its policy rate unchanged.",
    "url": "https://example.com/article",
    "published_et": "2026-12-01T07:00:00-05:00",
}
SENTENCES = [
    "The central bank left its policy rate unchanged.",
    "Officials cited persistent inflation.",
    "Inflation releases could move short-dated government bonds.",
]


class GeminiTests(unittest.TestCase):
    @patch.dict("os.environ", {"GEMINI_API_KEY": "test"})
    @patch("overnight_digest.genai.Client")
    def test_valid_response(self, client):
        generate = client.return_value.models.generate_content
        generate.return_value.text = json.dumps({"classification": "MARKET", "sentences": SENTENCES})
        self.assertEqual(gemini_summaries([(STORY, STORY["description"])]), {0: " ".join(SENTENCES)})
        self.assertEqual(client.call_args.kwargs["api_key"], "test")
        self.assertEqual(generate.call_args.kwargs["model"], "gemini-2.5-flash")
        payload = json.loads(generate.call_args.kwargs["contents"])
        self.assertEqual(payload["rss_summary"], STORY["summary"])
        self.assertEqual(payload["rss_description"], STORY["description"])

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test"})
    @patch("overnight_digest.genai.Client")
    @patch("overnight_digest.source_paragraphs", return_value=[])
    def test_timeout_fallback_deduplicates(self, source, client):
        client.return_value.models.generate_content.side_effect = TimeoutError
        story = dict(STORY, description="The central bank held rates. The central bank held rates.", summary="")
        result = render(*window(), [story])
        self.assertIn("Summary: The central bank held rates.\n", result)
        self.assertEqual(result.count("The central bank held rates."), 1)

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test"})
    @patch("overnight_digest.genai.Client")
    @patch("overnight_digest.source_paragraphs", return_value=[])
    def test_non_market_story_is_removed(self, source, client):
        generate = client.return_value.models.generate_content
        generate.return_value.text = json.dumps({"classification": "NOT_MARKET", "sentences": []})
        story = dict(STORY, title="Post Office criminal investigation")
        self.assertNotIn(story["title"], render(*window(), [story]))

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test"})
    @patch("overnight_digest.sleep")
    @patch("overnight_digest.genai.Client")
    def test_story_cap_and_delay(self, client, sleep):
        generate = client.return_value.models.generate_content
        generate.return_value.text = json.dumps({"classification": "NOT_MARKET", "sentences": []})
        gemini_summaries([(STORY, "")] * 25)
        self.assertEqual(generate.call_count, 20)
        self.assertEqual(sleep.call_count, 19)

    @patch.dict("os.environ", {"GEMINI_API_KEY": ""})
    @patch("overnight_digest.genai.Client")
    def test_missing_key(self, client):
        self.assertEqual(gemini_summaries([(STORY, "")]), {})
        client.assert_not_called()
