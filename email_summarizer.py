#!/usr/bin/env python3
"""
Email Summary Workflow
Fetches emails from specified senders, summarizes them, and sends back to inbox
"""

import os
import base64
import json
from datetime import datetime, timedelta
from google.auth.transport.requests import Request
from google.oauth2.service_account import Credentials
from google.auth.oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials as UserCredentials
import pickle
from googleapiclient.discovery import build
import anthropic

# Gmail API scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']

# Email senders to monitor
SENDERS = [
    'crew@morningbrew.com',
    'newsletter@egypt.enterpriseam.com',
    'no-reply@mail.therumble.app'
]

def authenticate_gmail():
    """Authenticate with Gmail API"""
    creds = None
    token_file = 'token.pickle'

    if os.path.exists(token_file):
        with open(token_file, 'rb') as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)

        with open(token_file, 'wb') as token:
            pickle.dump(creds, token)

    return build('gmail', 'v1', credentials=creds)

def get_emails_from_past_24h(service, sender):
    """Fetch emails from a specific sender from the past 24 hours"""
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y/%m/%d')
    query = f'from:{sender} after:{yesterday}'

    try:
        results = service.users().messages().list(
            userId='me', q=query).execute()
        messages = results.get('messages', [])

        emails = []
        for msg in messages:
            msg_data = service.users().messages().get(
                userId='me', id=msg['id']).execute()
            emails.append(msg_data)

        return emails
    except Exception as e:
        print(f"Error fetching emails from {sender}: {e}")
        return []

def extract_email_content(message):
    """Extract subject and body from email message"""
    headers = message['payload']['headers']
    subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')

    body = ""
    if 'parts' in message['payload']:
        for part in message['payload']['parts']:
            if part['mimeType'] == 'text/plain':
                data = part.get('body', {}).get('data', '')
                if data:
                    body += base64.urlsafe_b64decode(data).decode('utf-8')
    else:
        data = message['payload'].get('body', {}).get('data', '')
        if data:
            body = base64.urlsafe_b64decode(data).decode('utf-8')

    return subject, body[:1000]  # Limit to first 1000 chars

def summarize_email(subject, body):
    """Use Claude to summarize email according to criteria"""
    client = anthropic.Anthropic()

    prompt = f"""Analyze this email and provide a structured summary:

Subject: {subject}
Body: {body}

Provide ONLY:
1. Most important news: (1-2 sentences)
2. Key insights: (2-3 bullet points)
3. Stock market impact: (if any, mention positive/negative, otherwise "No direct impact")

Keep it concise."""

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=500,
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    return message.content[0].text

def create_summary_email_body(summaries_by_sender):
    """Create the email body with all summaries"""
    body = "Daily Email Summary\n" + "="*50 + "\n\n"

    for sender in SENDERS:
        body += f"📧 FROM: {sender}\n" + "-"*50 + "\n"
        if sender in summaries_by_sender and summaries_by_sender[sender]:
            for i, summary in enumerate(summaries_by_sender[sender], 1):
                body += f"\nEmail #{i}:\n{summary}\n\n"
        else:
            body += "No emails from this sender in the past 24 hours.\n\n"

    return body

def send_email(service, to, subject, body):
    """Send an email"""
    from email.mime.text import MIMEText

    message = MIMEText(body)
    message['to'] = to
    message['subject'] = subject

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    send_message = {'raw': raw}

    try:
        service.users().messages().send(userId='me', body=send_message).execute()
        print(f"Email sent successfully to {to}")
    except Exception as e:
        print(f"Error sending email: {e}")

def main():
    """Main workflow"""
    print("Starting email summary workflow...")

    # Authenticate with Gmail
    service = authenticate_gmail()
    print("✓ Gmail authenticated")

    # Fetch and summarize emails
    summaries_by_sender = {}

    for sender in SENDERS:
        print(f"\nFetching emails from {sender}...")
        emails = get_emails_from_past_24h(service, sender)

        if emails:
            summaries = []
            for email in emails:
                subject, body = extract_email_content(email)
                print(f"  Summarizing: {subject[:50]}...")
                summary = summarize_email(subject, body)
                summaries.append(summary)

            summaries_by_sender[sender] = summaries
            print(f"  ✓ Summarized {len(summaries)} email(s)")
        else:
            print(f"  No emails found from {sender}")

    # Create and send summary email
    print("\nCreating summary email...")
    summary_body = create_summary_email_body(summaries_by_sender)

    # Get user's email address
    profile = service.users().getProfile(userId='me').execute()
    user_email = profile['emailAddress']

    send_email(
        service,
        user_email,
        f"Daily Email Summary - {datetime.now().strftime('%Y-%m-%d')}",
        summary_body
    )

    print("\n✓ Workflow completed successfully!")

if __name__ == '__main__':
    main()
