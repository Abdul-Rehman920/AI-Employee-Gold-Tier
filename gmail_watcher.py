"""
Gmail Watcher for AI Employee System

This script monitors Gmail for important unread emails and creates
action markdown files in the Needs_Action folder for each new email.
"""

import base64
import json
import os
import time
from datetime import datetime
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
CREDENTIALS_FILE = ROOT_DIR / "client_secret_812546622423-du6enov7q8nhct2mopn5qkmm9c0o1157.apps.googleusercontent.com.json"
TOKEN_FILE = ROOT_DIR / "gmail_token.json"
PROCESSED_FILE = ROOT_DIR / "gmail_processed.json"
NEEDS_ACTION_FOLDER = ROOT_DIR / "Needs_Action"
PENDING_APPROVAL_FOLDER = ROOT_DIR / "Pending_Approval"

# Gmail API scope for reading emails
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# Check interval in seconds
CHECK_INTERVAL = 120


def authenticate_gmail():
    """
    Authenticate with Gmail API using OAuth2.
    
    Returns:
        Gmail API service object
        
    This function handles the OAuth2 authentication flow:
    1. Checks for existing valid token
    2. Refreshes token if expired
    3. Runs OAuth flow if no token exists
    4. Saves token for future use
    """
    creds = None
    
    # Load existing token if available
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    
    # Refresh or re-authenticate if needed
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("[INFO] Refreshing expired token...")
            creds.refresh(Request())
        else:
            print("[INFO] Starting OAuth2 authentication flow...")
            print("[INFO] Opening browser for authentication...")
            
            # Run the OAuth2 flow
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)
        
        # Save the token for future use
        with open(TOKEN_FILE, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
        
        print("[INFO] Token saved successfully")
    
    # Build and return the Gmail API service
    service = build("gmail", "v1", credentials=creds)
    return service


def load_processed_ids():
    """
    Load the set of already processed email IDs.
    
    Returns:
        Set of email IDs that have been processed
        
    This function reads the gmail_processed.json file to get
    the IDs of emails that have already been handled, preventing
    duplicate processing of the same emails.
    """
    if PROCESSED_FILE.exists():
        try:
            with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("processed_ids", []))
        except Exception as e:
            print(f"[WARNING] Failed to load processed IDs: {e}")
            return set()
    return set()


def save_processed_ids(processed_ids: set):
    """
    Save the set of processed email IDs to disk.
    
    Args:
        processed_ids: Set of email IDs to save
        
    This function writes the processed email IDs to gmail_processed.json
    so they won't be processed again in future runs.
    """
    try:
        data = {"processed_ids": list(processed_ids)}
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save processed IDs: {e}")


def get_email_body(payload: dict) -> str:
    """
    Extract the email body from the Gmail API payload.
    
    Args:
        payload: Email payload dictionary from Gmail API
        
    Returns:
        Email body as a string
        
    This function recursively searches through the email parts
    to find the text/plain or text/html content and decodes it
    from base64 encoding.
    """
    body = ""
    
    # Check for direct body
    if "body" in payload and "data" in payload["body"]:
        try:
            body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")
        except Exception:
            pass
    
    # Check parts for multipart emails
    if "parts" in payload:
        for part in payload["parts"]:
            # Prefer plain text over HTML
            if part.get("mimeType") == "text/plain":
                if "body" in part and "data" in part["body"]:
                    try:
                        body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8")
                        break
                    except Exception:
                        pass
            # Fallback to HTML if no plain text
            elif part.get("mimeType") == "text/html":
                if "body" in part and "data" in part["body"]:
                    try:
                        body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8")
                    except Exception:
                        pass
    
    return body


def check_gmail(service):
    """
    Check Gmail for new important unread emails.
    
    Args:
        service: Gmail API service object
        
    This function queries Gmail for unread important emails,
    processes each new email by creating a markdown action file,
    and tracks processed email IDs to avoid duplicates.
    """
    # Load already processed email IDs
    processed_ids = load_processed_ids()
    
    # Query for unread important emails
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Checking Gmail...")
    
    try:
        # Search for unread important emails
        results = service.users().messages().list(
            userId="me",
            q="is:unread is:important",
            maxResults=10
        ).execute()
        
        messages = results.get("messages", [])
        
        if not messages:
            print("[OK] No new important emails")
            return
        
        # Process each message
        new_emails_count = 0
        for message in messages:
            msg_id = message["id"]
            
            # Skip if already processed
            if msg_id in processed_ids:
                continue
            
            # Get full message details
            msg = service.users().messages().get(
                userId="me",
                id=msg_id
            ).execute()
            
            # Extract email details
            headers = msg["payload"]["headers"]
            subject = ""
            sender = ""
            sender_email = ""
            
            for header in headers:
                if header["name"] == "Subject":
                    subject = header["value"]
                elif header["name"] == "From":
                    sender = header["value"]
                    # Extract email from "Name <email@example.com>" format
                    if "<" in sender:
                        sender_email = sender.split("<")[1].strip(">")
                    else:
                        sender_email = sender
            
            # Get email body
            body = get_email_body(msg["payload"])
            preview = body[:200] if body else "No preview available"
            
            # Get received timestamp
            received = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Create action file for this email
            create_email_action_file(sender_email, sender, subject, preview, received)
            
            # Mark as processed
            processed_ids.add(msg_id)
            new_emails_count += 1
            
            print(f"[FOUND] New email from: {sender}")
        
        # Save updated processed IDs
        save_processed_ids(processed_ids)
        
        if new_emails_count == 0:
            print("[OK] No new important emails")
        else:
            print(f"[INFO] Processed {new_emails_count} new email(s)")
            
    except Exception as e:
        print(f"[ERROR] Failed to check Gmail: {e}")


def create_email_action_file(sender_email: str, sender: str, subject: str, preview: str, received: str):
    """
    Create a markdown action file for a new email.
    
    Args:
        sender_email: Sender's email address
        sender: Full sender string (name and email)
        subject: Email subject line
        preview: First 200 characters of email body
        received: Datetime when email was received
        
    This function creates a markdown file in the Needs_Action folder
    with email details and suggested actions. The filename includes
    the sender and timestamp for easy identification.
    """
    # Ensure folders exist
    NEEDS_ACTION_FOLDER.mkdir(parents=True, exist_ok=True)
    PENDING_APPROVAL_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Clean sender email for filename (replace @ and . with underscores)
    safe_sender = sender_email.replace("@", "_at_").replace(".", "_").replace(" ", "_")
    filename = f"EMAIL_{safe_sender}_{timestamp}.md"
    filepath = NEEDS_ACTION_FOLDER / filename
    
    # Create markdown content
    content = f"""---
type: email
from: {sender_email}
subject: {subject}
received: {received}
priority: high
status: pending
---

# New Email Received

## From
{sender}

## Subject
{subject}

## Preview
{preview}

## Suggested Actions
- [ ] Reply to sender
- [ ] Forward to relevant person
- [ ] Archive after processing

## To Reply
Create a file in Pending_Approval/ folder with your reply
"""
    
    # Write the file
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    
    print(f"[CREATED] Action file: {filename}")


def main():
    """
    Main entry point for the Gmail watcher script.
    
    This function authenticates with Gmail and runs a continuous
    loop that checks for new important emails every 120 seconds
    until interrupted by the user.
    """
    print("=" * 50)
    print("AI Employee - Gmail Watcher")
    print("=" * 50)
    print(f"[INFO] Checking Gmail every {CHECK_INTERVAL} seconds")
    print("[INFO] Query: is:unread is:important")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    try:
        # Authenticate with Gmail
        service = authenticate_gmail()
        print("[SUCCESS] Gmail authentication successful")
        
        # Run the first check immediately
        check_gmail(service)
        
        # Continue checking in a loop
        while True:
            time.sleep(CHECK_INTERVAL)
            check_gmail(service)
            
    except KeyboardInterrupt:
        # Handle graceful shutdown on Ctrl+C
        print("\n[INFO] Stopping Gmail watcher...")
    
    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
