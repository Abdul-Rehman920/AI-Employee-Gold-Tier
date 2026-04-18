"""
Twitter Poster for AI Employee System

This script manages Twitter/X posts using the Twitter API v2 via Tweepy.
Requires human approval before posting any tweets.
"""

import json
import os
import time
import tweepy
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
SOCIAL_PENDING_FOLDER = ROOT_DIR / "Social_Posts" / "Pending"
SOCIAL_DONE_FOLDER = ROOT_DIR / "Social_Posts" / "Done"
PENDING_APPROVAL_FOLDER = ROOT_DIR / "Pending_Approval"
APPROVED_FOLDER = ROOT_DIR / "Approved"
REJECTED_FOLDER = ROOT_DIR / "Rejected"
LOGS_FOLDER = ROOT_DIR / "Logs"
DASHBOARD_FILE = ROOT_DIR / "Dashboard.md"
PROCESSED_FILE = ROOT_DIR / "twitter_processed.json"

# Twitter character limit
TWITTER_MAX_CHARS = 280

# Check interval in seconds
CHECK_INTERVAL = 10

# Load environment variables from .env file
load_dotenv(ROOT_DIR / ".env")

# Twitter API credentials from environment variables
TWITTER_API_KEY = os.getenv("TWITTER_API_KEY", "")
TWITTER_API_SECRET = os.getenv("TWITTER_API_SECRET", "")
TWITTER_ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN", "")
TWITTER_ACCESS_TOKEN_SECRET = os.getenv("TWITTER_ACCESS_TOKEN_SECRET", "")
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")


def ensure_folders_exist():
    """
    Ensure all required folders exist, creating them if necessary.
    
    This function checks for the existence of all Twitter-related
    folders and creates them if they don't exist.
    """
    SOCIAL_PENDING_FOLDER.mkdir(parents=True, exist_ok=True)
    SOCIAL_DONE_FOLDER.mkdir(parents=True, exist_ok=True)
    PENDING_APPROVAL_FOLDER.mkdir(parents=True, exist_ok=True)
    APPROVED_FOLDER.mkdir(parents=True, exist_ok=True)
    REJECTED_FOLDER.mkdir(parents=True, exist_ok=True)
    LOGS_FOLDER.mkdir(parents=True, exist_ok=True)


def get_twitter_client():
    """
    Create and return a Tweepy client for Twitter API v2.
    
    Returns:
        Tweepy Client object or None if credentials are missing
        
    This function initializes a Tweepy client using the OAuth1
    credentials from environment variables.
    """
    try:
        client = tweepy.Client(
            bearer_token=TWITTER_BEARER_TOKEN,
            consumer_key=TWITTER_API_KEY,
            consumer_secret=TWITTER_API_SECRET,
            access_token=TWITTER_ACCESS_TOKEN,
            access_token_secret=TWITTER_ACCESS_TOKEN_SECRET,
            wait_on_rate_limit=True
        )
        return client
    except Exception as e:
        print(f"[ERROR] Failed to create Twitter client: {e}")
        return None


def read_pending_twitter_posts():
    """
    Read pending Twitter posts from Social_Posts/Pending/ folder.
    
    Returns:
        List of dictionaries containing post data
        
    This function scans the Social_Posts/Pending/ folder for markdown
    files with status: pending and "twitter" in platforms field.
    """
    posts = []
    
    if not SOCIAL_PENDING_FOLDER.exists():
        return posts
    
    for md_file in SOCIAL_PENDING_FOLDER.glob("*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
            
            # Parse frontmatter
            metadata = {}
            post_content = ""
            
            if content.startswith("---"):
                end_marker = content.find("---", 3)
                if end_marker > 3:
                    frontmatter = content[3:end_marker].strip()
                    
                    for line in frontmatter.split("\n"):
                        if ":" in line:
                            key, value = line.split(":", 1)
                            metadata[key.strip()] = value.strip()
                    
                    post_content = content[end_marker + 3:].strip()
            
            # Only include pending posts with twitter in platforms
            platforms = metadata.get("platforms", "").lower()
            if metadata.get("status") == "pending" and "twitter" in platforms and post_content:
                metadata["content"] = post_content
                metadata["filename"] = md_file.name
                metadata["filepath"] = md_file
                posts.append(metadata)
        
        except Exception as e:
            print(f"[ERROR] Failed to read post {md_file.name}: {e}")
    
    return posts


def create_approval_file(post_metadata: dict, post_content: str):
    """
    Create an approval file in Pending_Approval folder.
    
    Args:
        post_metadata: Dictionary containing post metadata
        post_content: The Twitter post content
        
    This function creates a markdown file in the Pending_Approval
    folder that requires human approval before the tweet can be posted.
    Includes character count for Twitter's 280 character limit.
    """
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"TWITTER_POST_{timestamp}.md"
    filepath = PENDING_APPROVAL_FOLDER / filename
    
    # Get current datetime
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Calculate character count
    char_count = len(post_content)
    
    # Truncate if over limit
    display_content = post_content
    if char_count > TWITTER_MAX_CHARS:
        display_content = post_content[:TWITTER_MAX_CHARS - 3] + "..."
    
    # Create markdown content
    content = f"""---
type: twitter_post
status: pending_approval
content: {display_content[:100]}...
created: {created}
---

# Twitter Post — Approval Required

## Post Content (max 280 characters)
{display_content}

## Character Count
{char_count}/{TWITTER_MAX_CHARS}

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


def post_tweet(text: str) -> dict:
    """
    Post a tweet using Twitter API v2.
    
    Args:
        text: The tweet content (max 280 characters)
        
    Returns:
        Dictionary with tweet_id and url if successful, error info otherwise
        
    This function uses Tweepy to post a tweet to the authenticated
    Twitter account.
    """
    print("[TW] Posting tweet...")
    
    # Check character count
    char_count = len(text)
    print(f"[TW] Character count: {char_count}/{TWITTER_MAX_CHARS}")
    
    # Truncate if over limit
    if char_count > TWITTER_MAX_CHARS:
        text = text[:TWITTER_MAX_CHARS - 3] + "..."
        print(f"[TW] Content truncated to {TWITTER_MAX_CHARS} characters")
    
    try:
        # Create Twitter client
        client = get_twitter_client()
        
        if client is None:
            return {"success": False, "error": "Twitter client not initialized"}
        
        # Post the tweet
        response = client.create_tweet(text=text)
        
        # Extract tweet ID from response
        if response.data and "id" in response.data:
            tweet_id = response.data["id"]
            tweet_url = f"https://twitter.com/user/status/{tweet_id}"
            print(f"[TW] ✅ Tweet posted! URL: {tweet_url}")
            return {"success": True, "tweet_id": tweet_id, "url": tweet_url}
        else:
            print(f"[ERROR] Twitter API returned unexpected response: {response}")
            return {"success": False, "error": "Unexpected response from Twitter"}
            
    except tweepy.errors.TweepyException as e:
        error_msg = f"Tweepy error: {str(e)}"
        print(f"[ERROR] Tweet failed: {error_msg}")
        return {"success": False, "error": error_msg}
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        print(f"[ERROR] Tweet failed: {error_msg}")
        return {"success": False, "error": error_msg}


def post_to_twitter(file_path: Path, metadata: dict) -> bool:
    """
    Post content to Twitter.
    
    Args:
        file_path: Path to the approved post file
        metadata: Dictionary containing post metadata
        
    Returns:
        True if posting was successful, False otherwise
        
    This function reads the post content and publishes it as a tweet.
    """
    try:
        # Read the full file to get complete content
        content = file_path.read_text(encoding="utf-8")
        
        # Extract tweet content (between ## Post Content and ## Character Count)
        tweet_content = ""
        if "## Post Content" in content:
            start_idx = content.find("## Post Content") + len("## Post Content")
            end_idx = content.find("## Character Count")
            if end_idx > start_idx:
                tweet_content = content[start_idx:end_idx].strip()
        
        # If we couldn't extract from sections, try content field from frontmatter
        if not tweet_content:
            # Look for the content in the main body
            if "---" in content:
                parts = content.split("---")
                if len(parts) >= 3:
                    tweet_content = parts[2].strip()
        
        if not tweet_content:
            print("[ERROR] No tweet content found")
            return False
        
        # Post to Twitter
        result = post_tweet(tweet_content)
        
        return result.get("success", False)
            
    except Exception as e:
        print(f"[ERROR] Failed to post to Twitter: {e}")
        return False


def log_action(filename: str, result: str, details: dict = None):
    """
    Append an action log entry to the daily log file.
    
    Args:
        filename: Name of the post file
        result: Result of the posting (success/failure)
        details: Optional additional details
        
    This function creates or appends to a JSON log file named
    with the current date (YYYY-MM-DD.json) in the Logs folder.
    """
    # Get today's log file path
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOGS_FOLDER / f"{today}.json"
    
    # Create log entry
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": "twitter_post",
        "filename": filename,
        "result": result,
        **(details or {})
    }
    
    try:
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


def move_to_done(file_path: Path):
    """
    Move a processed post file to Social_Posts/Done/ folder.
    
    Args:
        file_path: Path object pointing to the file to move
        
    This function moves the file to the Done folder, handling
    name conflicts by adding a timestamp if needed.
    """
    try:
        # Ensure Done folder exists
        SOCIAL_DONE_FOLDER.mkdir(parents=True, exist_ok=True)
        
        # Destination path
        dest_path = SOCIAL_DONE_FOLDER / file_path.name
        
        # Handle name conflicts by adding timestamp
        if dest_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest_path = SOCIAL_DONE_FOLDER / f"{file_path.stem}_{timestamp}{file_path.suffix}"
        
        # Move the file
        import shutil
        shutil.move(str(file_path), str(dest_path))
        print(f"[MOVED] {file_path.name} -> Social_Posts/Done/")
        
    except Exception as e:
        print(f"[ERROR] Failed to move {file_path.name}: {e}")


def get_approved_posts():
    """
    Get list of approved Twitter post files from Approved folder.
    
    Returns:
        List of Path objects for approved post files
        
    This function scans the Approved folder for TWITTER_POST
    files that are ready to be posted.
    """
    approved_files = []
    
    if not APPROVED_FOLDER.exists():
        return approved_files
    
    for md_file in APPROVED_FOLDER.glob("TWITTER_POST_*.md"):
        approved_files.append(md_file)
    
    return approved_files


def load_processed_posts():
    """
    Load the set of already processed post filenames.
    
    Returns:
        Set of post filenames that have been processed
        
    This function reads the twitter_processed.json file to get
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
    twitter_processed.json to prevent duplicate posting.
    """
    try:
        data = {"processed_posts": list(processed_posts)}
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save processed posts: {e}")


def process_pending_posts():
    """
    Process pending Twitter posts and create approval files.
    
    This function reads pending posts from Social_Posts/Pending/,
    and creates approval files in Pending_Approval/ folder.
    """
    posts = read_pending_twitter_posts()
    
    if not posts:
        return
    
    for post in posts:
        content = post.get("content", "")
        
        if content:
            create_approval_file(post, content)
            
            # Move original file to Done after creating approval
            filepath = post.get("filepath")
            if filepath and filepath.exists():
                import shutil
                SOCIAL_DONE_FOLDER.mkdir(parents=True, exist_ok=True)
                shutil.move(str(filepath), str(SOCIAL_DONE_FOLDER / filepath.name))


def process_approved_posts(processed_posts: set):
    """
    Process approved Twitter posts and publish them.
    
    Args:
        processed_posts: Set of already processed post filenames
        
    This function checks the Approved folder for pending posts,
    publishes them to Twitter, and moves them to Done.
    """
    approved_files = get_approved_posts()
    
    if not approved_files:
        return processed_posts
    
    for post_file in approved_files:
        filename = post_file.name
        
        # Skip if already processed
        if filename in processed_posts:
            continue
        
        print(f"[INFO] Processing approved tweet: {filename}")
        
        try:
            # Read metadata from file
            content = post_file.read_text(encoding="utf-8")
            metadata = {}
            
            if content.startswith("---"):
                end_marker = content.find("---", 3)
                if end_marker > 3:
                    frontmatter = content[3:end_marker].strip()
                    for line in frontmatter.split("\n"):
                        if ":" in line:
                            key, value = line.split(":", 1)
                            metadata[key.strip()] = value.strip()
            
            # Post to Twitter
            success = post_to_twitter(post_file, metadata)
            
            if success:
                print(f"[SUCCESS] Tweet posted: {filename}")
                
                # Log the action
                log_action(filename, "success")
                
                # Move to Done folder
                move_to_done(post_file)
                
                # Mark as processed
                processed_posts.add(filename)
            else:
                print(f"[FAILED] Could not post tweet: {filename}")
                log_action(filename, "failed")
                
        except Exception as e:
            print(f"[ERROR] Failed to process {filename}: {e}")
            log_action(filename, f"error: {e}")
    
    return processed_posts


def update_dashboard():
    """
    Update the Dashboard.md file with Twitter activity.
    
    This function updates the dashboard to reflect Twitter
    posting activity and current status.
    """
    try:
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Count pending Twitter approvals
        pending_count = 0
        if PENDING_APPROVAL_FOLDER.exists():
            pending_count = len(list(PENDING_APPROVAL_FOLDER.glob("TWITTER_POST_*.md")))
        
        # Determine status
        if pending_count == 0:
            status = "ALL CLEAR 🟢"
        else:
            status = f"NEEDS ATTENTION 🔴 ({pending_count} pending)"
        
        # Read current dashboard
        if DASHBOARD_FILE.exists():
            content = DASHBOARD_FILE.read_text(encoding="utf-8")
        else:
            return  # Don't create new dashboard, let orchestrator handle it
        
        # Update frontmatter if this is Silver tier dashboard
        if "pending_approvals:" in content:
            lines = content.split('\n')
            new_lines = []
            in_frontmatter = False
            
            for line in lines:
                if line.strip() == '---':
                    in_frontmatter = not in_frontmatter
                    new_lines.append(line)
                elif in_frontmatter and line.startswith('pending_approvals:'):
                    new_lines.append(f"pending_approvals: {pending_count}")
                elif in_frontmatter and line.startswith('status:'):
                    new_lines.append(f"status: {status}")
                elif in_frontmatter and line.startswith('last_updated:'):
                    new_lines.append(f"last_updated: {current_time}")
                else:
                    new_lines.append(line)
            
            content = '\n'.join(new_lines)
            DASHBOARD_FILE.write_text(content, encoding='utf-8')
        
    except Exception as e:
        print(f"[ERROR] Failed to update dashboard: {e}")


def check_credentials():
    """
    Check if required Twitter API credentials are configured.
    
    Returns:
        Dictionary showing which credentials are set
        
    This function checks the environment variables and reports
    which credentials are configured for Twitter API.
    """
    creds = {
        "api_key": bool(TWITTER_API_KEY),
        "api_secret": bool(TWITTER_API_SECRET),
        "access_token": bool(TWITTER_ACCESS_TOKEN),
        "access_token_secret": bool(TWITTER_ACCESS_TOKEN_SECRET),
        "bearer_token": bool(TWITTER_BEARER_TOKEN)
    }
    
    missing = []
    if not creds["api_key"]:
        missing.append("TWITTER_API_KEY")
    if not creds["api_secret"]:
        missing.append("TWITTER_API_SECRET")
    if not creds["access_token"]:
        missing.append("TWITTER_ACCESS_TOKEN")
    if not creds["access_token_secret"]:
        missing.append("TWITTER_ACCESS_TOKEN_SECRET")
    if not creds["bearer_token"]:
        missing.append("TWITTER_BEARER_TOKEN")
    
    if missing:
        print("[WARNING] Some credentials are not configured:")
        for cred in missing:
            print(f"  - {cred}")
        print("[INFO] Create a .env file with your Twitter API credentials")
        print("[INFO] Get credentials from: https://developer.twitter.com/")
        return False
    
    print("[INFO] All Twitter credentials configured")
    return True


def run_cycle(processed_posts: set):
    """
    Run one complete processing cycle.
    
    Args:
        processed_posts: Set of already processed post filenames
        
    This function executes one full cycle of:
    1. Processing pending posts (create approvals)
    2. Processing approved posts (publish to Twitter)
    3. Updating dashboard
    """
    # Process pending posts (create approval files)
    process_pending_posts()
    
    # Process approved posts (publish to Twitter)
    processed_posts = process_approved_posts(processed_posts)
    save_processed_posts(processed_posts)
    
    # Update dashboard
    update_dashboard()
    
    return processed_posts


def main():
    """
    Main entry point for the Twitter poster script.
    
    This function initializes the system, checks credentials,
    and runs a continuous loop that processes posts every 10 seconds.
    Human approval is ALWAYS required before posting.
    """
    print("=" * 50)
    print("AI Employee - Twitter Poster")
    print("=" * 50)
    print(f"[INFO] Checking every {CHECK_INTERVAL} seconds")
    print(f"[INFO] Character limit: {TWITTER_MAX_CHARS} characters")
    print("[INFO] Human approval ALWAYS required before posting")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    # Ensure all folders exist
    ensure_folders_exist()
    
    # Check credentials
    check_credentials()
    
    # Load previously processed posts
    processed_posts = load_processed_posts()
    print(f"[INFO] {len(processed_posts)} tweets already tracked")
    
    try:
        # Run initial cycle
        print("\n[INFO] Running initial cycle...")
        processed_posts = run_cycle(processed_posts)
        
        # Continue running in a loop
        while True:
            time.sleep(CHECK_INTERVAL)
            processed_posts = run_cycle(processed_posts)
            
    except KeyboardInterrupt:
        # Handle graceful shutdown on Ctrl+C
        print("\n[INFO] Stopping Twitter poster...")
    
    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
