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
    "morning": ("Morning Market Brief", "morning_brief.md"),
    "overnight": ("Overnight Market Digest", "overnight_digest.md"),
    "economic": ("Economic News", "daily_brief.txt"),
}

def newsletter_html(body):
    blocks = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("### "):
            blocks.append('<h3 style="font-size:19px;margin:22px 0 6px">' + escape(line[4:]) + '</h3>')
        elif line.startswith("## "):
            blocks.append('<h2 style="font-size:20px;border-bottom:1px solid #cbd5e1;padding-bottom:8px;margin-top:30px">' + escape(line[3:]) + '</h2>')
        elif line.startswith("# "):
            blocks.append('<h1 style="font-size:30px;margin:0 0 18px">' + escape(line[2:]) + '</h1>')
        else:
            safe = escape(line)
            safe = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a style="color:#175c9e" href="\2">\1</a>', safe)
            safe = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", safe)
            blocks.append('<p style="margin:6px 0 13px">' + safe + '</p>')
    return '<html><body style="margin:0;background:#f1f5f9"><div style="max-width:650px;margin:auto;padding:28px;background:white;font:16px/1.6 Arial,sans-serif;color:#172b42">' + "".join(blocks) + '</div></body></html>'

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
