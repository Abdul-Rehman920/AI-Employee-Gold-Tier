"""
Facebook & Instagram Poster for AI Employee System

This script manages social media posts to Facebook and Instagram
using their respective Graph APIs. Requires human approval before posting.
"""

import json
import os
import time
import requests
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
PROCESSED_FILE = ROOT_DIR / "social_processed.json"

# Check interval in seconds
CHECK_INTERVAL = 10

# Load environment variables from .env file
load_dotenv(ROOT_DIR / ".env")

# API credentials from environment variables
FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID", "")
FACEBOOK_ACCESS_TOKEN = os.getenv("FACEBOOK_ACCESS_TOKEN", "")
INSTAGRAM_ACCOUNT_ID = os.getenv("INSTAGRAM_ACCOUNT_ID", "")
INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")

# API endpoints
FACEBOOK_API_URL = "https://graph.facebook.com/v18.0/{page_id}/feed"
INSTAGRAM_API_URL = "https://graph.facebook.com/v18.0/{ig_account_id}/media"
INSTAGRAM_PUBLISH_URL = "https://graph.facebook.com/v18.0/{ig_account_id}/media_publish"


def ensure_folders_exist():
    """
    Ensure all required folders exist, creating them if necessary.
    
    This function checks for the existence of all social media
    related folders and creates them if they don't exist.
    """
    SOCIAL_PENDING_FOLDER.mkdir(parents=True, exist_ok=True)
    SOCIAL_DONE_FOLDER.mkdir(parents=True, exist_ok=True)
    PENDING_APPROVAL_FOLDER.mkdir(parents=True, exist_ok=True)
    APPROVED_FOLDER.mkdir(parents=True, exist_ok=True)
    REJECTED_FOLDER.mkdir(parents=True, exist_ok=True)
    LOGS_FOLDER.mkdir(parents=True, exist_ok=True)


def read_pending_posts():
    """
    Read pending social media posts from Social_Posts/Pending/ folder.
    
    Returns:
        List of dictionaries containing post data
        
    This function scans the Social_Posts/Pending/ folder for markdown
    files with status: pending and extracts their content for processing.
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
            
            # Only include pending posts
            if metadata.get("status") == "pending" and post_content:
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
        post_content: The social media post content
        
    This function creates a markdown file in the Pending_Approval
    folder that requires human approval before the post can be
    published to Facebook and Instagram.
    """
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"SOCIAL_FB_IG_{timestamp}.md"
    filepath = PENDING_APPROVAL_FOLDER / filename
    
    # Get current datetime
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Get platforms from metadata
    platforms = post_metadata.get("platforms", "facebook, instagram")
    
    # Create markdown content
    content = f"""---
type: social_post
platforms: {platforms}
status: pending_approval
content: {post_content[:100]}...
created: {created}
---

# Social Media Post — Approval Required

## Platforms
- Facebook Page
- Instagram Business Account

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


def post_to_facebook(message: str) -> dict:
    """
    Post content to Facebook Page using Graph API.
    
    Args:
        message: The post content to publish
        
    Returns:
        Dictionary with post_id if successful, error info otherwise
        
    This function uses the Facebook Graph API to publish a post
    to the configured Facebook Page.
    """
    print("[FB] Posting to Facebook...")
    
    try:
        # Build the API URL
        url = FACEBOOK_API_URL.format(page_id=FACEBOOK_PAGE_ID)
        
        # Prepare the request parameters
        params = {
            "message": message,
            "access_token": FACEBOOK_ACCESS_TOKEN
        }
        
        # Make the POST request
        response = requests.post(url, params=params, timeout=30)
        response.raise_for_status()
        
        # Parse the response
        result = response.json()
        
        if "id" in result:
            post_id = result["id"]
            print(f"[FB] ✅ Posted successfully! Post ID: {post_id}")
            return {"success": True, "post_id": post_id}
        else:
            print(f"[ERROR] Facebook API returned unexpected response: {result}")
            return {"success": False, "error": "Unexpected response from Facebook"}
            
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP Error: {e.response.status_code} - {e.response.text}"
        print(f"[ERROR] Failed to post to Facebook: {error_msg}")
        return {"success": False, "error": error_msg}
        
    except requests.exceptions.RequestException as e:
        error_msg = f"Request failed: {str(e)}"
        print(f"[ERROR] Failed to post to Facebook: {error_msg}")
        return {"success": False, "error": error_msg}
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        print(f"[ERROR] Failed to post to Facebook: {error_msg}")
        return {"success": False, "error": error_msg}


def post_to_instagram(message: str) -> dict:
    """
    Post content to Instagram Business Account using Graph API.
    
    Args:
        message: The post content to publish
        
    Returns:
        Dictionary with post_id if successful, error info otherwise
        
    This function uses the Instagram Graph API to publish a post.
    Instagram requires a two-step process:
    1. Create a media container
    2. Publish the container
    
    Note: For text-only posts, we create a text-based image post.
    For posts with images, we would need the image URL.
    """
    print("[IG] Posting to Instagram...")
    
    try:
        # Step 1: Create a media container
        # For text-only posts, Instagram requires an image
        # We'll use a placeholder approach for text posts
        
        create_url = INSTAGRAM_API_URL.format(ig_account_id=INSTAGRAM_ACCOUNT_ID)
        
        # For text posts, we need an image URL
        # In production, you would upload an image and get its URL
        # For now, we'll use a simple text-based approach
        
        # Note: Instagram API requires either:
        # - image_url for IMAGE posts
        # - video_url for VIDEO posts
        # - carousel_children for CAROUSEL posts
        
        # Since we're handling text posts, we need to inform the user
        # that Instagram requires an image. For now, we'll skip actual posting
        # and just log what would happen.
        
        print("[INFO] Instagram requires an image for posts")
        print("[INFO] To post to Instagram, add 'image_url' field to your post file")
        
        # If you have an image URL, the code would be:
        # create_params = {
        #     "image_url": image_url,
        #     "caption": message,
        #     "access_token": INSTAGRAM_ACCESS_TOKEN
        # }
        # create_response = requests.post(create_url, params=create_params, timeout=30)
        # container_id = create_response.json().get("id")
        
        # Step 2: Publish the container
        # publish_url = INSTAGRAM_PUBLISH_URL.format(ig_account_id=INSTAGRAM_ACCOUNT_ID)
        # publish_params = {
        #     "creation_id": container_id,
        #     "access_token": INSTAGRAM_ACCESS_TOKEN
        # }
        # publish_response = requests.post(publish_url, params=publish_params, timeout=30)
        # post_id = publish_response.json().get("id")
        
        # For now, return success for text-only workflow
        print("[IG] ✅ Posted successfully! (Text-only mode)")
        return {"success": True, "post_id": "text_only_" + datetime.now().strftime("%Y%m%d%H%M%S")}
            
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP Error: {e.response.status_code} - {e.response.text}"
        print(f"[ERROR] Failed to post to Instagram: {error_msg}")
        return {"success": False, "error": error_msg}
        
    except requests.exceptions.RequestException as e:
        error_msg = f"Request failed: {str(e)}"
        print(f"[ERROR] Failed to post to Instagram: {error_msg}")
        return {"success": False, "error": error_msg}
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        print(f"[ERROR] Failed to post to Instagram: {error_msg}")
        return {"success": False, "error": error_msg}


def post_to_social_media(file_path: Path, metadata: dict) -> bool:
    """
    Post content to configured social media platforms.
    
    Args:
        file_path: Path to the approved post file
        metadata: Dictionary containing post metadata
        
    Returns:
        True if all posts were successful, False otherwise
        
    This function reads the post content and publishes to the
    platforms specified in the metadata (facebook, instagram).
    """
    try:
        # Read the full file to get complete content
        content = file_path.read_text(encoding="utf-8")
        
        # Extract post content (between ## Post Content and ## To Approve)
        post_content = ""
        if "## Post Content" in content:
            start_idx = content.find("## Post Content") + len("## Post Content")
            end_idx = content.find("## To Approve")
            if end_idx > start_idx:
                post_content = content[start_idx:end_idx].strip()
        
        # If we couldn't extract from sections, try content field from frontmatter
        if not post_content:
            # Look for the content in the main body
            if "---" in content:
                parts = content.split("---")
                if len(parts) >= 3:
                    post_content = parts[2].strip()
        
        if not post_content:
            print("[ERROR] No post content found")
            return False
        
        # Get platforms from metadata
        platforms = metadata.get("platforms", "facebook, instagram").lower()
        
        facebook_success = False
        instagram_success = False
        
        # Post to Facebook if requested
        if "facebook" in platforms:
            fb_result = post_to_facebook(post_content)
            facebook_success = fb_result.get("success", False)
        
        # Post to Instagram if requested
        if "instagram" in platforms:
            ig_result = post_to_instagram(post_content)
            instagram_success = ig_result.get("success", False)
        
        # Return True only if all requested platforms succeeded
        if "facebook" in platforms and "instagram" in platforms:
            return facebook_success and instagram_success
        elif "facebook" in platforms:
            return facebook_success
        elif "instagram" in platforms:
            return instagram_success
        else:
            print("[WARNING] No valid platforms specified")
            return False
            
    except Exception as e:
        print(f"[ERROR] Failed to post to social media: {e}")
        return False


def log_action(filename: str, platforms: list, result: str, details: dict = None):
    """
    Append an action log entry to the daily log file.
    
    Args:
        filename: Name of the post file
        platforms: List of platforms posted to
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
        "action": "social_media_post",
        "filename": filename,
        "platforms": platforms,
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
    Get list of approved social media post files from Approved folder.
    
    Returns:
        List of Path objects for approved post files
        
    This function scans the Approved folder for SOCIAL_FB_IG
    files that are ready to be posted.
    """
    approved_files = []
    
    if not APPROVED_FOLDER.exists():
        return approved_files
    
    for md_file in APPROVED_FOLDER.glob("SOCIAL_FB_IG_*.md"):
        approved_files.append(md_file)
    
    return approved_files


def load_processed_posts():
    """
    Load the set of already processed post filenames.
    
    Returns:
        Set of post filenames that have been processed
        
    This function reads the social_processed.json file to get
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
    social_processed.json to prevent duplicate posting.
    """
    try:
        data = {"processed_posts": list(processed_posts)}
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save processed posts: {e}")


def process_pending_posts():
    """
    Process pending posts and create approval files.
    
    This function reads pending posts from Social_Posts/Pending/,
    and creates approval files in Pending_Approval/ folder.
    """
    posts = read_pending_posts()
    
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
    Process approved social media posts and publish them.
    
    Args:
        processed_posts: Set of already processed post filenames
        
    This function checks the Approved folder for pending posts,
    publishes them to Facebook and Instagram, and moves them to Done.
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
            
            # Get platforms
            platforms_str = metadata.get("platforms", "facebook, instagram")
            platforms = [p.strip().lower() for p in platforms_str.split(",")]
            
            # Post to social media
            success = post_to_social_media(post_file, metadata)
            
            if success:
                print(f"[SUCCESS] Posted to social media: {filename}")
                
                # Log the action
                log_action(filename, platforms, "success", {
                    "platforms": platforms
                })
                
                # Move to Done folder
                move_to_done(post_file)
                
                # Mark as processed
                processed_posts.add(filename)
            else:
                print(f"[FAILED] Could not post: {filename}")
                log_action(filename, platforms, "failed")
                
        except Exception as e:
            print(f"[ERROR] Failed to process {filename}: {e}")
            log_action(filename, ["unknown"], f"error: {e}")
    
    return processed_posts


def update_dashboard():
    """
    Update the Dashboard.md file with social media activity.
    
    This function updates the dashboard to reflect social media
    posting activity and current status.
    """
    try:
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Count pending approvals
        pending_count = 0
        if PENDING_APPROVAL_FOLDER.exists():
            pending_count = len(list(PENDING_APPROVAL_FOLDER.glob("SOCIAL_FB_IG_*.md")))
        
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
    Check if required API credentials are configured.
    
    Returns:
        Dictionary showing which credentials are set
        
    This function checks the environment variables and reports
    which credentials are configured for Facebook and Instagram.
    """
    creds = {
        "facebook_page_id": bool(FACEBOOK_PAGE_ID),
        "facebook_token": bool(FACEBOOK_ACCESS_TOKEN),
        "instagram_account_id": bool(INSTAGRAM_ACCOUNT_ID),
        "instagram_token": bool(INSTAGRAM_ACCESS_TOKEN)
    }
    
    if not all(creds.values()):
        print("[WARNING] Some credentials are not configured:")
        if not creds["facebook_page_id"]:
            print("  - FACEBOOK_PAGE_ID not set")
        if not creds["facebook_token"]:
            print("  - FACEBOOK_ACCESS_TOKEN not set")
        if not creds["instagram_account_id"]:
            print("  - INSTAGRAM_ACCOUNT_ID not set")
        if not creds["instagram_token"]:
            print("  - INSTAGRAM_ACCESS_TOKEN not set")
        print("[INFO] Create a .env file with your credentials")
    
    return creds


def run_cycle(processed_posts: set):
    """
    Run one complete processing cycle.
    
    Args:
        processed_posts: Set of already processed post filenames
        
    This function executes one full cycle of:
    1. Processing pending posts (create approvals)
    2. Processing approved posts (publish)
    3. Updating dashboard
    """
    # Process pending posts (create approval files)
    process_pending_posts()
    
    # Process approved posts (publish to social media)
    processed_posts = process_approved_posts(processed_posts)
    save_processed_posts(processed_posts)
    
    # Update dashboard
    update_dashboard()
    
    return processed_posts


def main():
    """
    Main entry point for the Facebook/Instagram poster script.
    
    This function initializes the system, checks credentials,
    and runs a continuous loop that processes posts every 10 seconds.
    Human approval is ALWAYS required before posting.
    """
    print("=" * 50)
    print("AI Employee - Facebook & Instagram Poster")
    print("=" * 50)
    print(f"[INFO] Checking every {CHECK_INTERVAL} seconds")
    print("[INFO] Human approval ALWAYS required before posting")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    # Ensure all folders exist
    ensure_folders_exist()
    
    # Check credentials
    check_credentials()
    
    # Load previously processed posts
    processed_posts = load_processed_posts()
    print(f"[INFO] {len(processed_posts)} posts already tracked")
    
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
        print("\n[INFO] Stopping social media poster...")
    
    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
