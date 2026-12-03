import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import email_reports

class EmailReportsTests(unittest.TestCase):
    def test_message_contains_report_and_attachment(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "overnight_digest.md").write_text("# Market headlines\nStory")
            msg = email_reports.build_message("overnight", "me@icloud.com", "me@icloud.com", Path(d))
            self.assertEqual(msg["Subject"], "Overnight Market Digest")
            self.assertIn("Market headlines", msg.get_body(preferencelist=("plain",)).get_content())
            self.assertEqual(next(msg.iter_attachments()).get_filename(), "overnight_digest.md")

    def test_empty_report_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "daily_brief.txt").write_text(" ")
            with self.assertRaises(ValueError):
                email_reports.build_message("economic", "a@icloud.com", "a@icloud.com", Path(d))

    @patch.dict("os.environ", {"EMAIL_ADDRESS": "me@icloud.com", "EMAIL_APP_PASSWORD": "secret"})
    @patch("email_reports.smtplib.SMTP")
    def test_smtp_send(self, smtp):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "daily_brief.txt").write_text("Daily report")
            email_reports.send("economic", Path(d))
            conn = smtp.return_value.__enter__.return_value
            conn.starttls.assert_called_once()
            conn.login.assert_called_once_with("me@icloud.com", "secret")
            self.assertEqual(conn.send_message.call_count, 1)

    @patch.dict("os.environ", {"EMAIL_ADDRESS": "", "EMAIL_APP_PASSWORD": ""})
    def test_missing_secrets_rejected(self):
        with self.assertRaises(ValueError):
            email_reports.send("economic")

    def test_morning_html_newsletter(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "morning_brief.md").write_text("# Morning Brief\n### Story & markets\n[Read article](https://example.com/story)\nSummary.")
            msg = email_reports.build_message("morning", "a@icloud.com", "a@icloud.com", Path(d))
            html = msg.get_body(preferencelist=("html",)).get_content()
            self.assertIn("Story &amp; markets", html)
            self.assertIn('href="https://example.com/story"', html)
            self.assertIn("Summary.", html)

    def test_newspaper_masthead_and_sections(self):
        html = email_reports.newsletter_html(
            "# Overnight Market Digest — December 3, 2026\n"
            "## Morning letter\nGood morning.\n"
            "## Sovereign rates\n**US** · 2Y 4% · 10Y 4.2% · 2s10s +20 bp\n"
            "## Overnight headlines\n### A < B\n"
            "[Read article](https://example.com/?a=1&b=2)\nSummary: Market news."
        )
        for expected in ("The Opening Bell", "December 3, 2026", "The Morning Letter",
                         "The Rates Desk", "The Overnight Dispatch", "A &lt; B",
                         "a=1&amp;b=2", "Market news.", "Georgia"):
            self.assertIn(expected, html)
        self.assertNotIn("Summary: Market news.", html)
