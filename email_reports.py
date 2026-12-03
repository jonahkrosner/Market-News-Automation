"""Send generated market reports through iCloud Mail SMTP."""
import argparse
import re
from html import escape
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORTS = {
    "morning": ("The Opening Bell — Morning Edition", "morning_brief.md"),
    "overnight": ("Overnight Market Digest", "overnight_digest.md"),
    "economic": ("Economic News", "daily_brief.txt"),
}

def newsletter_html(body):
    """Email-safe newspaper layout; all report content remains source-linked."""
    def inline(value):
        safe = escape(value)
        safe = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a style="color:#793b35;text-decoration:underline" href="\2">\1</a>', safe)
        return re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", safe)

    blocks = []
    edition = ""
    labels = {
        "Today's U.S. economic releases": "The Economic Diary",
        "Sovereign rates": "The Rates Desk",
        "Overnight headlines": "The Overnight Dispatch",
        "Morning letter": "The Morning Letter",
    }
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            edition = line[2:].split(" — ", 1)[-1]
        elif line.startswith("### "):
            blocks.append('<h3 style="font-family:Georgia,serif;font-size:23px;line-height:1.2;margin:22px 0 6px;color:#24201b">' + escape(line[4:]) + '</h3>')
        elif line.startswith("## "):
            name = line[3:]
            blocks.append('<h2 style="font-family:Georgia,serif;font-size:18px;letter-spacing:1px;text-transform:uppercase;color:#793b35;border-top:2px solid #302820;border-bottom:1px solid #b9ab94;padding:9px 0;margin:26px 0 13px">' + escape(labels.get(name, name)) + '</h2>')
        elif line.startswith("[Read article]"):
            blocks.append('<p style="font:12px/1.5 Arial,sans-serif;color:#73685a;margin:0 0 8px">' + inline(line) + '</p>')
        elif line.startswith("Summary: "):
            blocks.append('<p style="margin:0 0 15px">' + inline(line[9:]) + '</p>')
        elif line.startswith("- "):
            blocks.append('<p style="margin:5px 0;padding:5px 0;border-bottom:1px solid #ded4c2">' + inline(line[2:]) + '</p>')
        elif line.startswith("**") and " · 2Y " in line:
            blocks.append('<p style="font-size:14px;margin:0;padding:8px 0;border-bottom:1px solid #ded4c2">' + inline(line) + '</p>')
        else:
            blocks.append('<p style="margin:6px 0 13px">' + inline(line) + '</p>')
    masthead = (
        '<div style="text-align:center;border-bottom:4px double #302820;padding:5px 0 18px">'
        '<div style="font:11px Arial,sans-serif;letter-spacing:3px;color:#73685a">PRIVATE CIRCULATION &bull; MORNING EDITION</div>'
        '<h1 style="font:bold 46px/1.1 Georgia,Times New Roman,serif;letter-spacing:-2px;margin:12px 0 5px">The Opening Bell</h1>'
        '<div style="font:italic 16px Georgia,serif">A Private Letter on Global Financial Markets</div>'
        '<div style="font:11px Arial,sans-serif;letter-spacing:1px;margin-top:13px">NEW YORK &bull; LONDON &bull; ASIA &nbsp; | &nbsp; '
        + escape(edition) + '</div></div>'
    )
    footer = ('<div style="border-top:4px double #302820;margin-top:30px;padding-top:15px;text-align:center">'
              '<p style="font-style:italic;margin:0">Until the next opening bell.</p>'
              '<p style="font:10px Arial,sans-serif;letter-spacing:2px;color:#73685a">END OF MORNING EDITION</p></div>')
    return ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
            '<body style="margin:0;background:#e9e1d3"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#e9e1d3"><tr><td align="center" style="padding:12px">'
            '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:680px;background:#f8f3e8;border:1px solid #cfc3af"><tr><td style="padding:24px;font:17px/1.65 Georgia,Times New Roman,serif;color:#24201b">'
            + masthead + "".join(blocks) + footer + '</td></tr></table></td></tr></table></body></html>')

def build_message(kind, sender, recipient, root=ROOT):
    if kind not in REPORTS:
        raise ValueError("Unknown report kind")
    title, filename = REPORTS[kind]
    body = (root / filename).read_text(encoding="utf-8")
    if not body.strip():
        raise ValueError(f"{filename} is empty; refusing to send")
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = title
    msg.set_content(body)
    if kind == "morning":
        msg.add_alternative(newsletter_html(body), subtype="html")
    msg.add_attachment(body.encode("utf-8"), maintype="text", subtype="plain", filename=filename)
    return msg

def send(kind, root=ROOT):
    sender = os.environ.get("EMAIL_ADDRESS", "").strip()
    password = os.environ.get("EMAIL_APP_PASSWORD", "").strip()
    if not sender or not password:
        raise ValueError("EMAIL_ADDRESS and EMAIL_APP_PASSWORD secrets are required")
    msg = build_message(kind, sender, sender, root)
    with smtplib.SMTP("smtp.mail.me.com", 587, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(sender, password)
        smtp.send_message(msg)
    print(f"Sent {kind} report to {sender}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=REPORTS)
    send(parser.parse_args().kind)
