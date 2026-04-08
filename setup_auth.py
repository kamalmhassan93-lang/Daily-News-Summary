#!/usr/bin/env python3
"""
One-time Gmail authentication setup.
Run this script, visit the URL it gives you, sign in, then paste the code back.
"""
import json
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
]

flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
flow.redirect_uri = 'urn:ietf:wg:oauth:2.0:oob'

auth_url, _ = flow.authorization_url(prompt='consent')

print("\n" + "="*60)
print("STEP 1: Open this link in your browser (on your PC):")
print("="*60)
print(auth_url)
print("="*60)
print("\nSTEP 2: Sign in with your Gmail account")
print("STEP 3: Click Allow")
print("STEP 4: Copy the code shown on the screen")
print("STEP 5: Paste it below and press Enter\n")

code = input("Paste the code here: ").strip()

flow.fetch_token(code=code)
creds = flow.credentials

with open('token.json', 'w') as f:
    f.write(creds.to_json())

print("\nSuccess! token.json has been created.")
print("\nNow copy the contents below for your GitHub secret (GMAIL_TOKEN_JSON):")
print("="*60)
with open('token.json') as f:
    print(f.read())
print("="*60)
