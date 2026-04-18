# AI Employee — Gold Tier 🥇

## Features
- 📁 File System Monitoring
- 📧 Gmail Monitoring  
- 💬 WhatsApp Monitoring
- 📘 Facebook Auto-Post
- 📸 Instagram Auto-Post
- 🐦 Twitter/X Auto-Post
- 📊 Weekly CEO Briefing
- 🔄 Ralph Wiggum Autonomous Loop
- ✅ Human-in-the-Loop Approval System

## Setup

### 1. Install dependencies:
uv add watchdog google-auth google-auth-oauthlib google-api-python-client playwright tweepy requests facebook-sdk python-dotenv
uv run playwright install chromium

### 2. Add credentials:
- credentials.json → Gmail OAuth
- .env → Social media tokens

### 3. First time setup:
uv run gmail_watcher.py   # Login to Gmail
uv run whatsapp_watcher.py  # Scan QR code

## How to Run (7 Terminals)

Terminal 1: uv run filesystem_watcher.py
Terminal 2: uv run gmail_watcher.py
Terminal 3: uv run whatsapp_watcher.py
Terminal 4: uv run orchestrator.py
Terminal 5: uv run approval_watcher.py
Terminal 6: uv run facebook_instagram_poster.py
Terminal 7: uv run twitter_poster.py

## CEO Briefing (runs automatically Sunday 9 PM)
uv run ceo_briefing.py

## Ralph Loop (autonomous task)
uv run ralph_loop.py "your task here"
uv run ralph_loop.py "test" --demo

## Social Media Posting
1. Add post content to Social_Posts/Pending/ folder
2. Script creates approval file
3. Move to Approved/ folder
4. Script posts automatically

## Approval System
Pending_Approval/ → review here
Approved/ → move here to approve
Rejected/ → move here to reject
