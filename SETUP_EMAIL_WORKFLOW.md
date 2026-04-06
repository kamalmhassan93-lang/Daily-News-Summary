# Email Summary Workflow Setup

## Overview
This workflow fetches emails from 3 senders, summarizes them using Claude AI, and sends a daily digest to your inbox.

## Prerequisites
- Python 3.8+
- Anthropic API key (for Claude)
- Google Cloud Project with Gmail API enabled

## Setup Steps

### 1. Install Dependencies
```bash
pip install -r requirements-email.txt
```

### 2. Set Up Gmail API

**Step A: Create Google Cloud Project**
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. Enable the Gmail API
4. Create OAuth 2.0 credentials (Desktop application)
5. Download the credentials as `credentials.json`
6. Place `credentials.json` in the same directory as `email_summarizer.py`

**Step B: First Run (Interactive)**
```bash
python email_summarizer.py
```
- This will open a browser window for authentication
- Grant permissions to access Gmail
- A `token.pickle` file will be created automatically

### 3. Set Up Anthropic API Key
```bash
export ANTHROPIC_API_KEY='your-api-key-here'
```

### 4. Schedule Daily Execution

**Option A: Using Claude Code Schedule (Recommended)**
```bash
claude schedule --cron "0 9 * * *" --command "python /home/user/Daily-News-Summary/email_summarizer.py"
```
This runs at 9 AM daily.

**Option B: Using cron**
```bash
crontab -e
```
Add this line:
```
0 9 * * * cd /home/user/Daily-News-Summary && python email_summarizer.py
```

**Option C: Using Claude Code Loop**
```bash
/loop 24h /run email_summarizer.py
```

## Configuration

To change the email senders, edit the `SENDERS` list in `email_summarizer.py`:
```python
SENDERS = [
    'crew@morningbrew.com',
    'newsletter@egypt.enterpriseam.com',
    'no-reply@mail.therumble.app'
]
```

## Troubleshooting

**Authentication fails:**
- Delete `token.pickle` and run the script again
- Ensure `credentials.json` is in the correct directory

**No emails found:**
- Check that the senders are correct
- Check Gmail filters aren't hiding emails
- Verify the past 24 hours actually contain emails

**Claude API errors:**
- Verify your `ANTHROPIC_API_KEY` is set correctly
- Check your API quota and billing

## Manual Execution
```bash
python email_summarizer.py
```

---
Created with Claude Code
