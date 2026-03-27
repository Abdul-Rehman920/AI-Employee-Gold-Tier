"""
WhatsApp Watcher for AI Employee System

This script monitors WhatsApp Web for messages containing priority keywords
and creates action markdown files in the Needs_Action folder.
"""

import json
import time
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
SESSION_FOLDER = ROOT_DIR / "whatsapp_session"
NEEDS_ACTION_FOLDER = ROOT_DIR / "Needs_Action"
PROCESSED_FILE = ROOT_DIR / "whatsapp_processed.json"

# Keywords to monitor for (case-insensitive)
PRIORITY_KEYWORDS = ["urgent", "asap", "invoice", "payment", "help", "deadline", "money"]

# Check interval in seconds
CHECK_INTERVAL = 30

# WhatsApp Web URL
WHATSAPP_URL = "https://web.whatsapp.com"


def setup_browser(playwright):
    """
    Set up a persistent browser context with saved session.

    Args:
        playwright: Playwright instance

    Returns:
        Browser context object with persistent session

    This function creates a persistent browser context that saves
    login session data. This allows the user to scan the QR code
    only once - subsequent runs will use the saved session.
    
    Uses launch_persistent_context for proper session persistence.
    """
    # Ensure session folder exists
    SESSION_FOLDER.mkdir(parents=True, exist_ok=True)

    # Launch persistent browser context directly
    # This combines browser launch and context creation with session storage
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(SESSION_FOLDER),
        headless=False,
        viewport={"width": 1280, "height": 720},
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )

    return context


def load_processed_messages():
    """
    Load the set of already processed message IDs.
    
    Returns:
        Set of message identifiers that have been processed
        
    This function reads the whatsapp_processed.json file to get
    the IDs of messages that have already been handled, preventing
    duplicate processing of the same messages.
    """
    if PROCESSED_FILE.exists():
        try:
            with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("processed_messages", []))
        except Exception as e:
            print(f"[WARNING] Failed to load processed messages: {e}")
            return set()
    return set()


def save_processed_messages(processed_messages: set):
    """
    Save the set of processed message identifiers to disk.
    
    Args:
        processed_messages: Set of message identifiers to save
        
    This function writes the processed message IDs to whatsapp_processed.json
    so they won't be processed again in future runs.
    """
    try:
        data = {"processed_messages": list(processed_messages)}
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save processed messages: {e}")


def check_keywords(text: str) -> list:
    """
    Check which priority keywords are found in the text.
    
    Args:
        text: Message text to check
        
    Returns:
        List of keywords found in the text
        
    This function performs case-insensitive matching of priority
    keywords against the message text.
    """
    if not text:
        return []
    
    text_lower = text.lower()
    found_keywords = []
    
    for keyword in PRIORITY_KEYWORDS:
        if keyword in text_lower:
            found_keywords.append(keyword)
    
    return found_keywords


def create_whatsapp_action_file(contact: str, message: str, keywords: list):
    """
    Create a markdown action file for a WhatsApp message.
    
    Args:
        contact: Contact name who sent the message
        message: Full message text
        keywords: List of keywords found in the message
        
    This function creates a markdown file in the Needs_Action folder
    with message details and suggested actions. The filename includes
    the contact name and timestamp for easy identification.
    """
    # Ensure folder exists
    NEEDS_ACTION_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Clean contact name for filename (replace special chars)
    safe_contact = contact.replace(" ", "_").replace("/", "_").replace("\\", "_")[:30]
    filename = f"WHATSAPP_{safe_contact}_{timestamp}.md"
    filepath = NEEDS_ACTION_FOLDER / filename
    
    # Get current datetime
    received = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Create preview (first 100 chars)
    preview = message[:100] if message else "No preview available"
    
    # Create markdown content
    content = f"""---
type: whatsapp
from: {contact}
message_preview: {preview}
received: {received}
keywords_found: {', '.join(keywords)}
status: pending
priority: high
---

# WhatsApp Message — Action Required

## From
{contact}

## Message
{message}

## Keywords Detected
{', '.join(keywords)}

## Suggested Actions
- [ ] Reply to contact
- [ ] Create invoice if requested
- [ ] Schedule follow-up
"""
    
    # Write the file
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    
    print(f"[CREATED] Action file: {filename}")


def check_whatsapp_messages(page, processed_messages: set) -> tuple:
    """
    Check WhatsApp Web for unread messages with priority keywords.

    Args:
        page: Playwright page object
        processed_messages: Set of already processed message IDs

    Returns:
        Tuple of (new processed messages set, count of new messages found)

    This function scans WhatsApp Web for unread messages, checks for
    priority keywords, and creates action files for matching messages.
    Uses improved selectors for reliable message detection.
    """
    print("[WA] Checking WhatsApp messages...")

    new_processed = processed_messages.copy()
    new_count = 0

    try:
        # Wait for WhatsApp main interface with improved selectors
        chat_loaded = False
        chat_selectors = ['#side', '[data-testid="chat-list"]', 'div[role="main"]']
        
        for selector in chat_selectors:
            try:
                if page.wait_for_selector(selector, timeout=5000):
                    chat_loaded = True
                    break
            except PlaywrightTimeout:
                continue
        
        if not chat_loaded:
            print("[WARNING] WhatsApp chat list not found - may not be logged in")
            return new_processed, new_count

        # Find all message/chat elements using improved selectors
        # These selectors target chat items in the chat list
        message_selectors = [
            'div[role="row"]',
            'div[aria-label*="unread"]',
            'span[data-testid="icon-unread-count"]',
            'div[data-testid="chat-list"] > div',
            'div[data-testid="cell-frame"]'
        ]

        messages_found = []

        # Try to find messages using different selectors
        for selector in message_selectors:
            try:
                elements = page.query_selector_all(selector)
                if elements:
                    messages_found = elements
                    break
            except Exception:
                continue

        if not messages_found:
            print("[OK] No urgent messages")
            return new_processed, new_count

        # Process each message element
        for msg_element in messages_found[-20:]:  # Check last 20 messages
            try:
                # Get message text
                message_text = msg_element.inner_text()

                if not message_text or len(message_text) < 2:
                    continue

                # Create a unique ID for this message
                msg_id = f"{hash(message_text)}_{len(message_text)}"

                # Skip if already processed
                if msg_id in processed_messages:
                    continue

                # Check for priority keywords
                keywords = check_keywords(message_text)

                if keywords:
                    # Try to get contact name from the page
                    contact = "Unknown Contact"
                    try:
                        # Try to find contact name in nearby elements
                        parent = msg_element.locator("..")
                        contact_el = parent.query_selector('span[title]')
                        if contact_el:
                            contact = contact_el.get_attribute("title") or contact
                    except Exception:
                        pass

                    # Create action file
                    create_whatsapp_action_file(contact, message_text, keywords)

                    # Mark as processed
                    new_processed.add(msg_id)
                    new_count += 1
                    
                    print(f"[FOUND] Urgent message from: {contact}")
                    
            except Exception as e:
                # Skip messages that can't be processed
                continue
        
        if new_count == 0:
            print("[OK] No urgent messages")
        
    except Exception as e:
        print(f"[ERROR] Failed to check WhatsApp messages: {e}")
    
    return new_processed, new_count


def wait_for_whatsapp_login(page):
    """
    Wait for WhatsApp Web to be fully loaded and logged in.

    Args:
        page: Playwright page object

    Returns:
        True if logged in, False otherwise

    This function checks if WhatsApp Web is loaded and the user is
    authenticated. It waits for the main chat interface to appear.
    Uses improved selectors and longer wait times for reliable detection.
    """
    try:
        # Wait a bit for page to initially load
        print("[INFO] Waiting for WhatsApp Web to load (10 seconds)...")
        time.sleep(10)

        # Selectors for logged-in state
        logged_in_selectors = [
            '#side',
            '[data-testid="chat-list"]',
            '[data-testid="default-user"]',
            'div[role="main"]'
        ]

        # Selectors for QR code (not logged in)
        qr_selectors = [
            'canvas[aria-label="Scan me!"]',
            '[data-testid="qrcode"]',
            '[data-testid="qr-code"]'
        ]

        # First, check if already logged in
        print("[INFO] Checking login status...")
        for selector in logged_in_selectors:
            try:
                if page.wait_for_selector(selector, timeout=5000):
                    print("[INFO] WhatsApp Web appears to be logged in")
                    time.sleep(3)  # Wait for chats to load
                    return True
            except PlaywrightTimeout:
                continue

        # Not logged in - check for QR code
        qr_found = False
        for selector in qr_selectors:
            try:
                if page.wait_for_selector(selector, timeout=3000):
                    qr_found = True
                    break
            except PlaywrightTimeout:
                continue

        if qr_found or True:  # Assume QR code page even if selector not found
            print("[INFO] Please scan QR code in the browser window...")
            print("[INFO] Waiting for authentication (up to 60 seconds)...")

            # Wait for login by watching for logged-in selectors
            start_time = time.time()
            max_wait = 60  # 60 seconds

            while time.time() - start_time < max_wait:
                for selector in logged_in_selectors:
                    try:
                        if page.wait_for_selector(selector, timeout=2000):
                            print("[SUCCESS] WhatsApp logged in successfully!")
                            time.sleep(3)  # Extra wait for chats to load
                            return True
                    except PlaywrightTimeout:
                        continue

            print("[WARNING] Login timeout - may not be fully authenticated")
            return False

        print("[WARNING] Could not detect login state")
        return False

    except Exception as e:
        print(f"[ERROR] Error checking login status: {e}")
        return False


def main():
    """
    Main entry point for the WhatsApp watcher script.
    
    This function sets up Playwright, opens WhatsApp Web with
    persistent session, and runs a continuous loop that checks
    for priority messages every 30 seconds.
    """
    print("=" * 50)
    print("AI Employee - WhatsApp Watcher")
    print("=" * 50)
    print(f"[INFO] Checking WhatsApp every {CHECK_INTERVAL} seconds")
    print(f"[INFO] Keywords: {', '.join(PRIORITY_KEYWORDS)}")
    print("[INFO] Session saved in: whatsapp_session/")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    # Load previously processed messages
    processed_messages = load_processed_messages()
    print(f"[INFO] {len(processed_messages)} messages already tracked")
    
    with sync_playwright() as playwright:
        try:
            # Set up browser with persistent session
            # launch_persistent_context creates context with a default page
            context = setup_browser(playwright)
            
            # Get the first page from the context (already created)
            page = context.pages[0] if context.pages else context.new_page()

            # Navigate to WhatsApp Web
            print(f"[INFO] Opening {WHATSAPP_URL}...")
            page.goto(WHATSAPP_URL)
            
            # Wait for login
            if not wait_for_whatsapp_login(page):
                print("[WARNING] Login not detected. Script will continue but may not work properly.")
            
            # Give WhatsApp time to fully load messages
            print("[INFO] Waiting for messages to load...")
            time.sleep(5)
            
            # Run the first check
            check_whatsapp_messages(page, processed_messages)
            
            # Save processed messages
            save_processed_messages(processed_messages)
            
            # Continue checking in a loop
            while True:
                time.sleep(CHECK_INTERVAL)
                processed_messages, _ = check_whatsapp_messages(page, processed_messages)
                save_processed_messages(processed_messages)
                
        except KeyboardInterrupt:
            # Handle graceful shutdown on Ctrl+C
            print("\n[INFO] Stopping WhatsApp watcher...")
        
        except Exception as e:
            # Handle any unexpected errors
            print(f"[ERROR] Unexpected error: {e}")
            raise
        
        finally:
            # Clean up
            try:
                context.close()
            except Exception:
                pass
            
            print("[INFO] WhatsApp watcher stopped.")


if __name__ == "__main__":
    main()
