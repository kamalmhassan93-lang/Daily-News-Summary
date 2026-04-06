#!/usr/bin/env python3
"""
Daily Email Summarizer
Reads emails from the past 24h, summarizes them with Claude, and sends a digest.

Environment variables:
  ANTHROPIC_API_KEY   - Required. Your Anthropic API key.
  GMAIL_TOKEN_JSON    - Required in CI. JSON string from a previously authorized token.
  SENDERS             - Optional. Comma-separated sender emails to filter by.
                        Set to "*" or leave unset to summarize ALL unread emails.
  SUMMARY_EMAIL       - Optional. Recipient address. Defaults to your own Gmail address.
"""

import os
import base64
import json
import re
from datetime import datetime, timedelta
from html.parser import HTMLParser
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import pickle

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
import anthropic

# --- Configuration -----------------------------------------------------------

# Minimum scopes needed: readonly to fetch, send to deliver the digest
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
]

# Senders to monitor. Set SENDERS env var (comma-separated) to override.
# Set to "*" or leave unset to read ALL unread emails from the past 24h.
_env_senders = os.environ.get('SENDERS', '').strip()
if _env_senders and _env_senders != '*':
    SENDERS = [s.strip() for s in _env_senders.split(',') if s.strip()]
else:
    # Default to these newsletters; set SENDERS="*" to read all unread
    SENDERS = [
        'crew@morningbrew.com',
        'newsletter@egypt.enterpriseam.com',
        'no-reply@mail.therumble.app',
    ]
    if _env_senders == '*':
        SENDERS = []  # empty means "all unread"

MAX_BODY_CHARS = 12_000  # chars per email sent to Claude


# --- Gmail Authentication ----------------------------------------------------

def authenticate_gmail():
    """
    Authenticate with Gmail. Supports two modes:
      1. CI / headless: load token from GMAIL_TOKEN_JSON env var (JSON string).
      2. Local first run: load from token.json file; fall back to token.pickle.
    Never attempts interactive OAuth in headless mode.
    """
    creds = None
    token_json_env = os.environ.get('GMAIL_TOKEN_JSON', '').strip()

    if token_json_env:
        # Headless / GitHub Actions path
        info = json.loads(token_json_env)
        creds = Credentials.from_authorized_user_info(info, SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        elif not creds.valid:
            raise RuntimeError(
                "GMAIL_TOKEN_JSON is invalid or expired with no refresh token. "
                "Re-run the local auth flow and update the secret."
            )
    elif os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            _save_token(creds)
    elif os.path.exists('token.pickle'):
        # Backwards-compat: migrate old pickle to JSON
        with open('token.pickle', 'rb') as fh:
            creds = pickle.load(fh)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        _save_token(creds)
        os.remove('token.pickle')
        print("Migrated token.pickle → token.json")
    else:
        # First-time local interactive flow
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
        except ImportError:
            raise RuntimeError(
                "google-auth-oauthlib is required for the first-time auth flow. "
                "Run: pip install google-auth-oauthlib"
            )
        if not os.path.exists('credentials.json'):
            raise FileNotFoundError(
                "credentials.json not found. Download it from Google Cloud Console "
                "(OAuth 2.0 Desktop client) and place it in this directory."
            )
        flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
        creds = flow.run_local_server(port=0)
        _save_token(creds)
        print("token.json saved — copy its contents into the GMAIL_TOKEN_JSON secret.")

    return build('gmail', 'v1', credentials=creds)


def _save_token(creds):
    with open('token.json', 'w') as fh:
        fh.write(creds.to_json())


# --- Email Fetching ----------------------------------------------------------

def get_recent_emails(service):
    """
    Fetch emails from the past 24 hours.
    If SENDERS list is non-empty, filter by those senders.
    Otherwise fetch all unread emails.
    Returns list of (sender_label, subject, body) tuples.
    """
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y/%m/%d')
    results = []

    if SENDERS:
        for sender in SENDERS:
            query = f'from:{sender} after:{yesterday}'
            results.extend(_fetch_messages(service, query, label=sender))
    else:
        query = f'is:unread after:{yesterday}'
        results.extend(_fetch_messages(service, query, label=None))

    return results


def _fetch_messages(service, query, label):
    """Fetch and parse messages matching a Gmail query."""
    emails = []
    try:
        resp = service.users().messages().list(userId='me', q=query).execute()
        for msg_ref in resp.get('messages', []):
            msg = service.users().messages().get(
                userId='me', id=msg_ref['id'], format='full').execute()
            subject, body, sender_addr = _extract_content(msg)
            display_label = label or sender_addr
            if body.strip():
                emails.append((display_label, subject, body))
            else:
                print(f"  Skipped (empty body): {subject[:60]}")
    except Exception as exc:
        print(f"  Error fetching '{query}': {exc}")
    return emails


def _extract_content(message):
    """Recursively extract subject, plain-text body, and sender from a message."""
    headers = message['payload'].get('headers', [])
    subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
    sender_addr = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')

    plain_parts = []
    html_parts = []
    _collect_parts(message['payload'], plain_parts, html_parts)

    if plain_parts:
        body = '\n'.join(plain_parts)
    elif html_parts:
        body = _strip_html('\n'.join(html_parts))
    else:
        body = ''

    return subject, body[:MAX_BODY_CHARS], sender_addr


def _collect_parts(part, plain_parts, html_parts):
    """Walk MIME tree recursively, collecting text/plain and text/html leaves."""
    mime = part.get('mimeType', '')
    if mime == 'text/plain':
        data = part.get('body', {}).get('data', '')
        if data:
            plain_parts.append(base64.urlsafe_b64decode(data).decode('utf-8', errors='replace'))
    elif mime == 'text/html':
        data = part.get('body', {}).get('data', '')
        if data:
            html_parts.append(base64.urlsafe_b64decode(data).decode('utf-8', errors='replace'))
    elif mime.startswith('multipart/'):
        for sub in part.get('parts', []):
            _collect_parts(sub, plain_parts, html_parts)


class _HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self._lines = []

    def handle_data(self, data):
        text = data.strip()
        if text:
            self._lines.append(text)

    def get_text(self):
        return '\n'.join(self._lines)


def _strip_html(html_text):
    stripper = _HTMLStripper()
    stripper.feed(html_text)
    # Collapse excessive blank lines
    text = stripper.get_text()
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text


# --- Summarization -----------------------------------------------------------

def summarize_all_emails(emails):
    """
    Send all emails to Claude in a single batched prompt.
    Returns a list of dicts: {sender, subject, summary}.
    """
    if not emails:
        return []

    client = anthropic.Anthropic()

    # Build a single structured prompt
    email_blocks = []
    for i, (sender, subject, body) in enumerate(emails, 1):
        email_blocks.append(
            f"--- EMAIL {i} ---\n"
            f"From: {sender}\n"
            f"Subject: {subject}\n\n"
            f"{body}"
        )

    combined = '\n\n'.join(email_blocks)

    prompt = f"""You are a concise news analyst. Below are {len(emails)} emails received today.

For EACH email produce a JSON object with these exact keys:
  "index": (integer, matching the EMAIL N number)
  "headline": (one punchy sentence summarizing the main topic)
  "bullets": (array of 2-4 short bullet strings covering key points)
  "market_impact": (one sentence: stock/market relevance, or "No direct market impact")

Return a JSON array containing one object per email. No markdown fences, no extra text.

{combined}
"""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: return raw text wrapped in a single item
        print("Warning: Claude returned non-JSON, using raw text.")
        return [{"index": i + 1, "sender": s, "subject": sub, "headline": raw,
                 "bullets": [], "market_impact": ""}
                for i, (s, sub, _) in enumerate(emails)]

    # Attach sender/subject back to each summary
    summaries = []
    for item in parsed:
        idx = item.get('index', 0) - 1
        if 0 <= idx < len(emails):
            sender, subject, _ = emails[idx]
            summaries.append({
                "sender": sender,
                "subject": subject,
                "headline": item.get("headline", ""),
                "bullets": item.get("bullets", []),
                "market_impact": item.get("market_impact", ""),
            })
    return summaries


# --- Email Composition -------------------------------------------------------

def build_html_email(summaries, run_date):
    """Build a clean HTML digest email."""
    cards_html = ''
    for s in summaries:
        bullets_html = ''.join(f'<li>{b}</li>' for b in s['bullets'])
        cards_html += f"""
        <div style="background:#fff;border:1px solid #e0e0e0;border-radius:8px;
                    padding:20px 24px;margin-bottom:20px;">
          <div style="font-size:11px;color:#888;margin-bottom:4px;">{s['sender']}</div>
          <div style="font-size:13px;color:#555;margin-bottom:8px;font-style:italic;">
            {s['subject']}
          </div>
          <div style="font-size:16px;font-weight:600;color:#1a1a1a;margin-bottom:12px;">
            {s['headline']}
          </div>
          <ul style="margin:0 0 12px 0;padding-left:20px;color:#333;font-size:14px;
                     line-height:1.6;">
            {bullets_html}
          </ul>
          <div style="font-size:12px;color:#007bff;border-top:1px solid #f0f0f0;
                      padding-top:10px;margin-top:10px;">
            Market: {s['market_impact']}
          </div>
        </div>
        """

    no_email_notice = ''
    if not summaries:
        no_email_notice = '<p style="color:#888;">No emails found in the past 24 hours.</p>'

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
             background:#f5f5f5;margin:0;padding:0;">
  <div style="max-width:680px;margin:32px auto;padding:0 16px;">
    <div style="background:#1a1a1a;border-radius:8px 8px 0 0;padding:24px 28px;">
      <h1 style="color:#fff;margin:0;font-size:22px;">Daily Email Summary</h1>
      <div style="color:#aaa;font-size:13px;margin-top:4px;">{run_date}</div>
    </div>
    <div style="background:#f5f5f5;padding:24px 0;">
      {cards_html}
      {no_email_notice}
    </div>
    <div style="text-align:center;font-size:11px;color:#aaa;padding:16px 0 32px;">
      Generated by your Daily Email Summarizer &middot; Powered by Claude
    </div>
  </div>
</body>
</html>"""
    return html


def build_plain_email(summaries, run_date):
    """Plain-text fallback for the digest."""
    lines = [f"Daily Email Summary — {run_date}", "=" * 60, ""]
    for s in summaries:
        lines.append(f"FROM: {s['sender']}")
        lines.append(f"SUBJECT: {s['subject']}")
        lines.append(f"HEADLINE: {s['headline']}")
        for b in s['bullets']:
            lines.append(f"  • {b}")
        lines.append(f"MARKET: {s['market_impact']}")
        lines.append("")
    if not summaries:
        lines.append("No emails found in the past 24 hours.")
    return '\n'.join(lines)


def send_digest(service, to_addr, summaries, run_date):
    """Send the HTML+plain digest email."""
    subject = f"Daily Email Summary — {run_date}"
    html_body = build_html_email(summaries, run_date)
    plain_body = build_plain_email(summaries, run_date)

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['To'] = to_addr
    msg.attach(MIMEText(plain_body, 'plain'))
    msg.attach(MIMEText(html_body, 'html'))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service.users().messages().send(userId='me', body={'raw': raw}).execute()
    print(f"Digest sent to {to_addr}")


# --- Main --------------------------------------------------------------------

def main():
    run_date = datetime.now().strftime('%B %d, %Y')
    print(f"=== Daily Email Summarizer — {run_date} ===")

    print("Authenticating with Gmail...")
    service = authenticate_gmail()
    print("Gmail authenticated.")

    print("Fetching emails from the past 24 hours...")
    emails = get_recent_emails(service)
    print(f"Found {len(emails)} email(s) to summarize.")

    if emails:
        print("Summarizing with Claude (single batched request)...")
        summaries = summarize_all_emails(emails)
        print(f"Generated {len(summaries)} summary/summaries.")
    else:
        summaries = []

    profile = service.users().getProfile(userId='me').execute()
    to_addr = os.environ.get('SUMMARY_EMAIL', profile['emailAddress'])

    send_digest(service, to_addr, summaries, run_date)
    print("Done.")


if __name__ == '__main__':
    main()
