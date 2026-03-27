# AI Employee — Silver Tier

## What is this?
An autonomous AI Employee that monitors Gmail, WhatsApp, 
auto-posts on LinkedIn, and processes files — all with 
human approval for sensitive actions.

## Setup (One Time Only)

### 1. Install dependencies:
uv add watchdog google-auth google-auth-oauthlib google-api-python-client playwright
uv run playwright install chromium

### 2. Add credentials.json to project folder
(Download from Google Cloud Console)

### 3. First run Gmail (will open browser for login):
uv run gmail_watcher.py

### 4. First run WhatsApp (scan QR code):
uv run whatsapp_watcher.py

## How to Run (5 Terminals)

### Terminal 1 — File Watcher:
uv run filesystem_watcher.py

### Terminal 2 — Gmail Watcher:
uv run gmail_watcher.py

### Terminal 3 — WhatsApp Watcher:
uv run whatsapp_watcher.py

### Terminal 4 — Orchestrator:
uv run orchestrator.py

### Terminal 5 — Approval Watcher:
uv run approval_watcher.py

## How Approvals Work
1. AI detects something needing action
2. File appears in Pending_Approval/ folder
3. YOU review the file in VS Code
4. Move file to Approved/ → AI takes action
5. Move file to Rejected/ → AI cancels action

## Folder Structure
- Inbox/              → Drop files here
- Needs_Action/       → Pending AI tasks
- Pending_Approval/   → YOUR approval needed here ⚠️
- Approved/           → Move files here to approve
- Rejected/           → Move files here to reject
- Plans/              → AI planning files
- Done/               → Completed tasks
- Logs/               → Daily activity logs
- whatsapp_session/   → WhatsApp login session
- linkedin_session/   → LinkedIn login session

## View Dashboard
Open Dashboard.md in VS Code
