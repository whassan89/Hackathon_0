import os
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from base_watcher import BaseWatcher

load_dotenv()

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send'
]

class GmailWatcher(BaseWatcher):
    def __init__(self):
        vault_path = os.getenv('VAULT_PATH')
        super().__init__(vault_path, check_interval=120)
        self.creds = self._load_credentials()
        self.service = build('gmail', 'v1', credentials=self.creds)
        self.processed_ids = set()

    def _load_credentials(self):
        token_path = os.getenv('GMAIL_TOKEN', 'token.json')
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            open(token_path, 'w').write(creds.to_json())
        return creds

    def check_for_updates(self) -> list:
        results = self.service.users().messages().list(
            userId='me',
            q='is:unread'
        ).execute()
        messages = results.get('messages', [])
        return [m for m in messages if m['id'] not in self.processed_ids]

    def create_action_file(self, message) -> Path:
        msg = self.service.users().messages().get(
            userId='me',
            id=message['id']
        ).execute()

        headers = {h['name']: h['value'] for h in msg['payload']['headers']}
        sender = headers.get('From', 'Unknown')
        subject = headers.get('Subject', 'No Subject')
        snippet = msg.get('snippet', '')

        content = f"""---
type: email
from: {sender}
subject: {subject}
received: {datetime.now().isoformat()}
priority: high
status: pending
---

## Email Content
{snippet}

## Suggested Actions
- [ ] Reply to sender
- [ ] Forward to relevant party
- [ ] Archive after processing
"""
        filepath = self.needs_action / f'EMAIL_{message["id"]}.md'
        filepath.write_text(content, encoding='utf-8')
        self.processed_ids.add(message['id'])
        return filepath


if __name__ == '__main__':
    watcher = GmailWatcher()
    watcher.run()
