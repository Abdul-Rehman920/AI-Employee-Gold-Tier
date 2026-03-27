"""
LinkedIn Poster for AI Employee System

This script manages LinkedIn posts by reading scheduled posts,
creating approval files, and posting to LinkedIn when approved.
"""

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
LINKEDIN_POSTS_FILE = ROOT_DIR / "linkedin_posts.md"
SESSION_FOLDER = ROOT_DIR / "linkedin_session"
PENDING_APPROVAL_FOLDER = ROOT_DIR / "Pending_Approval"
APPROVED_FOLDER = ROOT_DIR / "Approved"
DONE_FOLDER = ROOT_DIR / "Done"
REJECTED_FOLDER = ROOT_DIR / "Rejected"
LOGS_FOLDER = ROOT_DIR / "Logs"
PROCESSED_FILE = ROOT_DIR / "linkedin_processed.json"

# LinkedIn URL
LINKEDIN_URL = "https://www.linkedin.com"

# Check interval in seconds
CHECK_INTERVAL = 60


def setup_browser(playwright):
    """
    Set up a persistent browser context with saved LinkedIn session.
    
    Args:
        playwright: Playwright instance
        
    Returns:
        Browser context object
        
    This function creates a persistent browser context that saves
    login session data. This allows the user to log in to LinkedIn
    only once - subsequent runs will use the saved session.
    """
    # Ensure session folder exists
    SESSION_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Launch browser in non-headless mode so user can see and interact
    browser = playwright.chromium.launch(
        headless=False,
        args=[
            "--disable-dev-shm-usage",
            "--no-sandbox",
            "--disable-setuid-sandbox"
        ]
    )
    
    # Create persistent context with session storage
    context = browser.new_context(
        user_data_dir=str(SESSION_FOLDER),
        viewport={"width": 1280, "height": 720}
    )
    
    return context


def read_pending_posts():
    """
    Read pending LinkedIn posts from linkedin_posts.md file.
    
    Returns:
        List of dictionaries containing post data
        
    This function parses the linkedin_posts.md file and extracts
    posts that have status: pending and are scheduled for the
    current time window (within 1 hour).
    """
    posts = []
    
    if not LINKEDIN_POSTS_FILE.exists():
        print(f"[INFO] No posts file found: {LINKEDIN_POSTS_FILE.name}")
        return posts
    
    try:
        content = LINKEDIN_POSTS_FILE.read_text(encoding="utf-8")
        
        # Split content by --- separators to get individual posts
        sections = content.split("---")
        
        current_post = None
        for section in sections:
            section = section.strip()
            
            if not section:
                continue
            
            # Check if this section has frontmatter (status/scheduled_for)
            if "status:" in section or "scheduled_for:" in section:
                # This is a post with metadata
                lines = section.split("\n")
                post_data = {
                    "status": "",
                    "scheduled_for": "",
                    "content": ""
                }
                
                in_frontmatter = True
                content_lines = []
                
                for line in lines:
                    if "status:" in line:
                        post_data["status"] = line.split(":", 1)[1].strip()
                    elif "scheduled_for:" in line:
                        post_data["scheduled_for"] = line.split(":", 1)[1].strip()
                    else:
                        # Everything else is content
                        if line.strip():
                            content_lines.append(line)
                            in_frontmatter = False
                
                post_data["content"] = "\n".join(content_lines).strip()
                
                if post_data["status"] == "pending" and post_data["content"]:
                    posts.append(post_data)
        
        return posts
        
    except Exception as e:
        print(f"[ERROR] Failed to read posts file: {e}")
        return []


def check_post_schedule(scheduled_for: str) -> bool:
    """
    Check if a post is scheduled for the current time window.
    
    Args:
        scheduled_for: Scheduled time string from post metadata
        
    Returns:
        True if post should be processed now, False otherwise
        
    This function checks if the scheduled time is within a 1-hour
    window from the current time. It supports various time formats
    including "tomorrow 9am", "today 2pm", etc.
    """
    now = datetime.now()
    
    try:
        # Parse the scheduled time
        scheduled_str = scheduled_for.lower().strip()
        
        # Handle "tomorrow" keyword
        if "tomorrow" in scheduled_str:
            tomorrow = now + timedelta(days=1)
            # Extract time (e.g., "9am", "9:00am", "09:00")
            time_str = scheduled_str.replace("tomorrow", "").strip()
            scheduled = parse_time_string(time_str, tomorrow)
        elif "today" in scheduled_str:
            # Extract time
            time_str = scheduled_str.replace("today", "").strip()
            scheduled = parse_time_string(time_str, now)
        else:
            # Try to parse as absolute datetime
            scheduled = parse_time_string(scheduled_str, now)
        
        if scheduled is None:
            # If we can't parse, assume it's ready to post
            print(f"[INFO] Could not parse schedule '{scheduled_for}', treating as ready")
            return True
        
        # Check if within 1 hour window (before or after scheduled time)
        window_start = scheduled - timedelta(hours=1)
        window_end = scheduled + timedelta(hours=1)
        
        return window_start <= now <= window_end
        
    except Exception as e:
        print(f"[WARNING] Error checking schedule: {e}")
        return False


def parse_time_string(time_str: str, base_date: datetime) -> datetime:
    """
    Parse a time string and return a datetime object.
    
    Args:
        time_str: Time string like "9am", "2pm", "09:00"
        base_date: Base date to use for the datetime
        
    Returns:
        datetime object or None if parsing fails
        
    This function handles various time formats including
    12-hour format with am/pm and 24-hour format.
    """
    time_str = time_str.strip().lower()
    
    # Try various formats
    formats = [
        "%I%p",      # 9am, 2pm
        "%I:%M%p",   # 9:00am, 2:30pm
        "%H:%M",     # 09:00, 14:30
        "%H",        # 09, 14
    ]
    
    for fmt in formats:
        try:
            parsed = datetime.strptime(time_str, fmt)
            return base_date.replace(
                hour=parsed.hour,
                minute=parsed.minute,
                second=0,
                microsecond=0
            )
        except ValueError:
            continue
    
    # If no format matches, return None
    return None


def create_approval_file(post_content: str):
    """
    Create an approval file in Pending_Approval folder.
    
    Args:
        post_content: The LinkedIn post content
        
    This function creates a markdown file in the Pending_Approval
    folder that requires human approval before the post can be
    published to LinkedIn.
    """
    # Ensure folders exist
    PENDING_APPROVAL_FOLDER.mkdir(parents=True, exist_ok=True)
    APPROVED_FOLDER.mkdir(parents=True, exist_ok=True)
    REJECTED_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"LINKEDIN_POST_{timestamp}.md"
    filepath = PENDING_APPROVAL_FOLDER / filename
    
    # Get current datetime
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Create markdown content
    content = f"""---
type: linkedin_post
status: pending_approval
created: {created}
---

# LinkedIn Post — Approval Required

## Post Content
{post_content}

## To Approve
Move this file to /Approved folder

## To Reject  
Move this file to /Rejected folder
"""
    
    # Write the file
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    
    print(f"[CREATED] Approval file: {filename}")
    return filename


def get_approved_posts():
    """
    Get list of approved LinkedIn post files from Approved folder.
    
    Returns:
        List of Path objects for approved post files
        
    This function scans the Approved folder for LINKEDIN_POST
    files that are ready to be posted.
    """
    approved_files = []
    
    if not APPROVED_FOLDER.exists():
        return approved_files
    
    for md_file in APPROVED_FOLDER.glob("LINKEDIN_POST_*.md"):
        approved_files.append(md_file)
    
    return approved_files


def post_to_linkedin(page, post_content: str) -> bool:
    """
    Post content to LinkedIn using browser automation.
    
    Args:
        page: Playwright page object
        post_content: The content to post
        
    Returns:
        True if post was successful, False otherwise
        
    This function navigates to LinkedIn, finds the post creation
    interface, enters the content, and submits the post.
    """
    try:
        print("[INFO] Navigating to LinkedIn...")
        
        # Go to LinkedIn
        page.goto(LINKEDIN_URL, timeout=30000)
        time.sleep(3)
        
        # Wait for page to load
        try:
            page.wait_for_selector('div[role="main"]', timeout=10000)
        except PlaywrightTimeout:
            print("[WARNING] LinkedIn main element not found")
        
        # Look for the "Start a post" button/input area
        post_selectors = [
            'button:has-text("Start a post")',
            'div[role="button"]:has-text("Start a post")',
            'button:has-text("Start")',
            '.share-box-feed-entry__trigger',
        ]
        
        post_button = None
        for selector in post_selectors:
            try:
                post_button = page.query_selector(selector)
                if post_button:
                    break
            except Exception:
                continue
        
        if post_button:
            print("[INFO] Found post creation button, clicking...")
            post_button.click()
            time.sleep(2)
        else:
            print("[WARNING] Could not find post creation button")
            # Try to proceed anyway
        
        # Wait for post dialog to appear
        time.sleep(2)
        
        # Find the text input area for the post
        text_selectors = [
            'div[role="textbox"][data-placeholder*="post"]',
            'div[contenteditable="true"]',
            '.ql-editor',
            'div[aria-label*="post"]',
        ]
        
        text_input = None
        for selector in text_selectors:
            try:
                text_input = page.query_selector(selector)
                if text_input:
                    break
            except Exception:
                continue
        
        if text_input:
            print("[INFO] Found text input area...")
            
            # Click to focus
            text_input.click()
            time.sleep(1)
            
            # Type the post content
            print("[INFO] Entering post content...")
            
            # Use keyboard type for better compatibility
            for char in post_content:
                page.keyboard.type(char, delay=50)
                time.sleep(0.01)
            
            time.sleep(2)
            
            # Find and click the Post button
            post_submit_selectors = [
                'button:has-text("Post")',
                'button:has-text("Share")',
                'button[aria-label*="Post"]',
                'button[aria-label*="Share"]',
            ]
            
            submit_button = None
            for selector in post_submit_selectors:
                try:
                    submit_button = page.query_selector(selector)
                    if submit_button:
                        # Make sure it's visible and enabled
                        if submit_button.is_visible() and submit_button.is_enabled():
                            break
                        submit_button = None
                except Exception:
                    continue
            
            if submit_button:
                print("[INFO] Clicking Post button...")
                submit_button.click()
                time.sleep(3)
                
                # Wait for confirmation
                print("[INFO] Waiting for post confirmation...")
                time.sleep(2)
                
                return True
            else:
                print("[WARNING] Could not find Post button")
                return False
        else:
            print("[WARNING] Could not find text input area")
            return False
            
    except Exception as e:
        print(f"[ERROR] Failed to post to LinkedIn: {e}")
        return False


def wait_for_linkedin_login(page):
    """
    Wait for LinkedIn to be fully loaded and logged in.
    
    Args:
        page: Playwright page object
        
    Returns:
        True if logged in, False otherwise
        
    This function checks if LinkedIn is loaded and the user is
    authenticated by looking for user-specific elements.
    """
    try:
        print("[INFO] Waiting for LinkedIn to load...")
        
        # Check for login indicators
        login_indicators = [
            'img[alt*="Me"]',
            '.global-nav__me',
            'button:has-text("Start a post")',
        ]
        
        for selector in login_indicators:
            try:
                page.wait_for_selector(selector, timeout=10000)
                print("[INFO] LinkedIn appears to be logged in")
                return True
            except PlaywrightTimeout:
                continue
        
        # Check for login page
        if "login" in page.url.lower():
            print("[INFO] Please log in to LinkedIn...")
            print("[INFO] Waiting for authentication (up to 120 seconds)...")
            
            # Wait for user to log in
            try:
                page.wait_for_url("https://www.linkedin.com/feed/*", timeout=120000)
                print("[SUCCESS] LinkedIn logged in successfully!")
                time.sleep(2)
                return True
            except PlaywrightTimeout:
                print("[WARNING] Login timeout")
                return False
        
        print("[INFO] LinkedIn session loaded")
        return True
        
    except Exception as e:
        print(f"[ERROR] Error checking LinkedIn login: {e}")
        return False


def log_linkedin_action(filename: str, result: str):
    """
    Append an action log entry to the daily log file.
    
    Args:
        filename: Name of the post file
        result: Result of the posting (success/failure)
        
    This function creates or appends to a JSON log file named
    with the current date in the Logs folder.
    """
    # Get today's log file path
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOGS_FOLDER / f"{today}.json"
    
    # Create log entry
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": "linkedin_post",
        "filename": filename,
        "result": result
    }
    
    try:
        # Ensure logs folder exists
        LOGS_FOLDER.mkdir(parents=True, exist_ok=True)
        
        # Read existing logs or start with empty list
        if log_file.exists():
            with open(log_file, 'r', encoding='utf-8') as f:
                logs = json.load(f)
        else:
            logs = []
        
        # Append new entry
        logs.append(log_entry)
        
        # Write updated logs back to file
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(logs, f, indent=2)
            
    except Exception as e:
        print(f"[ERROR] Failed to write log: {e}")


def load_processed_posts():
    """
    Load the set of already processed post filenames.
    
    Returns:
        Set of post filenames that have been processed
        
    This function reads the linkedin_processed.json file to get
    the names of posts that have already been handled.
    """
    if PROCESSED_FILE.exists():
        try:
            with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("processed_posts", []))
        except Exception as e:
            print(f"[WARNING] Failed to load processed posts: {e}")
            return set()
    return set()


def save_processed_posts(processed_posts: set):
    """
    Save the set of processed post filenames to disk.
    
    Args:
        processed_posts: Set of post filenames to save
        
    This function writes the processed post filenames to
    linkedin_processed.json to prevent duplicate posting.
    """
    try:
        data = {"processed_posts": list(processed_posts)}
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save processed posts: {e}")


def process_approved_posts(page, processed_posts: set):
    """
    Process approved LinkedIn posts and publish them.
    
    Args:
        page: Playwright page object
        processed_posts: Set of already processed post filenames
        
    This function checks the Approved folder for pending posts,
    publishes them to LinkedIn, and moves them to Done folder.
    """
    approved_files = get_approved_posts()
    
    if not approved_files:
        return processed_posts
    
    for post_file in approved_files:
        filename = post_file.name
        
        # Skip if already processed
        if filename in processed_posts:
            continue
        
        print(f"[INFO] Processing approved post: {filename}")
        
        try:
            # Read the post content from the file
            content = post_file.read_text(encoding="utf-8")
            
            # Extract post content (between ## Post Content and ## To Approve)
            post_content = ""
            if "## Post Content" in content:
                start_idx = content.find("## Post Content") + len("## Post Content")
                end_idx = content.find("## To Approve")
                if end_idx > start_idx:
                    post_content = content[start_idx:end_idx].strip()
            
            if not post_content:
                print(f"[WARNING] No content found in {filename}")
                continue
            
            # Post to LinkedIn
            success = post_to_linkedin(page, post_content)
            
            if success:
                print(f"[SUCCESS] Posted to LinkedIn: {filename}")
                
                # Move to Done folder
                DONE_FOLDER.mkdir(parents=True, exist_ok=True)
                dest_path = DONE_FOLDER / filename
                post_file.rename(dest_path)
                
                # Log the action
                log_linkedin_action(filename, "success")
                
                # Mark as processed
                processed_posts.add(filename)
            else:
                print(f"[FAILED] Could not post: {filename}")
                log_linkedin_action(filename, "failed")
                
        except Exception as e:
            print(f"[ERROR] Failed to process {filename}: {e}")
            log_linkedin_action(filename, f"error: {e}")
    
    return processed_posts


def check_and_create_approvals():
    """
    Check pending posts and create approval files for scheduled ones.
    
    This function reads pending posts from linkedin_posts.md,
    checks if they're scheduled for the current time window,
    and creates approval files for those that are ready.
    """
    posts = read_pending_posts()
    
    if not posts:
        print("[INFO] No pending posts to process")
        return
    
    for post in posts:
        scheduled_for = post.get("scheduled_for", "")
        content = post.get("content", "")
        
        # Check if post is scheduled for current time
        if check_post_schedule(scheduled_for):
            print(f"[INFO] Post scheduled for now: {scheduled_for}")
            create_approval_file(content)
        else:
            print(f"[INFO] Post not yet due: {scheduled_for}")


def main():
    """
    Main entry point for the LinkedIn poster script.
    
    This function sets up Playwright, opens LinkedIn with
    persistent session, and runs a continuous loop that:
    1. Checks for scheduled posts and creates approval files
    2. Processes approved posts and publishes them
    """
    print("=" * 50)
    print("AI Employee - LinkedIn Poster")
    print("=" * 50)
    print(f"[INFO] Checking every {CHECK_INTERVAL} seconds")
    print("[INFO] Session saved in: linkedin_session/")
    print("[INFO] Human approval ALWAYS required before posting")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    # Load previously processed posts
    processed_posts = load_processed_posts()
    print(f"[INFO] {len(processed_posts)} posts already tracked")
    
    with sync_playwright() as playwright:
        try:
            # Set up browser with persistent session
            context = setup_browser(playwright)
            page = context.new_page()
            
            # Navigate to LinkedIn
            page.goto(LINKEDIN_URL)
            
            # Wait for login
            if not wait_for_linkedin_login(page):
                print("[WARNING] Login not detected. Script will continue but may not work properly.")
            
            # Run the first cycle
            print("\n[CYCLE] Checking for scheduled posts...")
            check_and_create_approvals()
            
            print("[CYCLE] Processing approved posts...")
            processed_posts = process_approved_posts(page, processed_posts)
            save_processed_posts(processed_posts)
            
            # Continue checking in a loop
            while True:
                time.sleep(CHECK_INTERVAL)
                
                print("\n[CYCLE] Checking for scheduled posts...")
                check_and_create_approvals()
                
                print("[CYCLE] Processing approved posts...")
                processed_posts = process_approved_posts(page, processed_posts)
                save_processed_posts(processed_posts)
                
        except KeyboardInterrupt:
            # Handle graceful shutdown on Ctrl+C
            print("\n[INFO] Stopping LinkedIn poster...")
        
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
            
            print("[INFO] LinkedIn poster stopped.")


if __name__ == "__main__":
    main()
