"""
Approval Watcher for AI Employee System

This script monitors the Approved/ and Rejected/ folders and takes
appropriate actions based on the type of each approved/rejected item.
"""

import json
import shutil
import time
from datetime import datetime
from pathlib import Path


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
APPROVED_FOLDER = ROOT_DIR / "Approved"
REJECTED_FOLDER = ROOT_DIR / "Rejected"
DONE_FOLDER = ROOT_DIR / "Done"
LOGS_FOLDER = ROOT_DIR / "Logs"
DASHBOARD_FILE = ROOT_DIR / "Dashboard.md"

# Check interval in seconds
CHECK_INTERVAL = 10


def ensure_folders_exist():
    """
    Ensure all required folders exist, creating them if necessary.
    
    This function checks for the existence of Approved, Rejected,
    Done, and Logs folders. If any folder doesn't exist, it creates
    it with parent directories as needed.
    """
    APPROVED_FOLDER.mkdir(parents=True, exist_ok=True)
    REJECTED_FOLDER.mkdir(parents=True, exist_ok=True)
    DONE_FOLDER.mkdir(parents=True, exist_ok=True)
    LOGS_FOLDER.mkdir(parents=True, exist_ok=True)


def get_files_in_folder(folder: Path) -> list:
    """
    Get all markdown files in a specified folder.
    
    Args:
        folder: Path object pointing to the folder to scan
        
    Returns:
        List of Path objects for each .md file in the folder
        
    This function scans the specified folder for all .md files
    and returns them as a list of Path objects.
    """
    if not folder.exists():
        return []
    
    return list(folder.glob("*.md"))


def read_file_metadata(file_path: Path) -> dict:
    """
    Read and parse the frontmatter metadata from a markdown file.
    
    Args:
        file_path: Path object pointing to the markdown file
        
    Returns:
        Dictionary containing the parsed metadata
        
    This function extracts the YAML-like frontmatter from the
    beginning of a markdown file and returns it as a dictionary.
    """
    metadata = {}
    
    try:
        content = file_path.read_text(encoding="utf-8")
        
        # Find frontmatter between --- markers
        if content.startswith("---"):
            end_marker = content.find("---", 3)
            if end_marker > 3:
                frontmatter = content[3:end_marker].strip()
                
                # Parse key: value pairs
                for line in frontmatter.split("\n"):
                    if ":" in line:
                        key, value = line.split(":", 1)
                        metadata[key.strip()] = value.strip()
        
        return metadata
        
    except Exception as e:
        print(f"[WARNING] Failed to read metadata from {file_path.name}: {e}")
        return {}


def log_action(action_type: str, details: dict):
    """
    Append an action log entry to the daily log file.
    
    Args:
        action_type: Type of action (approval/rejection)
        details: Dictionary containing action details
        
    This function creates or appends to a JSON log file named
    with the current date (YYYY-MM-DD.json) in the Logs folder.
    """
    # Get today's log file path
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOGS_FOLDER / f"{today}.json"
    
    # Create log entry
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": action_type,
        **details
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


def move_to_done(file_path: Path, status: str = "approved"):
    """
    Move a processed file to the Done folder.
    
    Args:
        file_path: Path object pointing to the file to move
        status: Status to mark the file with (approved/rejected)
        
    This function moves the file to the Done folder, handling
    name conflicts by adding a timestamp if needed.
    """
    try:
        # Destination path
        dest_path = DONE_FOLDER / file_path.name
        
        # Handle name conflicts by adding timestamp
        if dest_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest_path = DONE_FOLDER / f"{file_path.stem}_{timestamp}{file_path.suffix}"
        
        # Move the file
        shutil.move(str(file_path), str(dest_path))
        print(f"[MOVED] {file_path.name} -> Done/ ({status})")
        
    except Exception as e:
        print(f"[ERROR] Failed to move {file_path.name}: {e}")


def process_email_approval(file_path: Path, metadata: dict):
    """
    Process an approved email action.
    
    Args:
        file_path: Path object pointing to the approved email file
        metadata: Dictionary containing file metadata
        
    This function handles approved email actions by logging
    the approval and preparing the email for sending.
    """
    # Extract recipient from metadata or filename
    recipient = metadata.get("to", "unknown")
    
    # If recipient not in metadata, try to extract from filename
    if recipient == "unknown":
        filename = file_path.name
        if "EMAIL_" in filename:
            # Try to extract from filename pattern
            parts = filename.replace("EMAIL_", "").split("_")
            if parts:
                recipient = parts[0].replace("_at_", "@").replace("_", ".")
    
    print(f"[APPROVED] Ready to send email to {recipient}")
    
    # Log the approval
    log_action("email_approved", {
        "recipient": recipient,
        "approved_by": "human",
        "result": "queued_for_send"
    })
    
    # Move to Done folder
    move_to_done(file_path, "approved")


def process_linkedin_post_approval(file_path: Path, metadata: dict):
    """
    Process an approved LinkedIn post action.
    
    Args:
        file_path: Path object pointing to the approved post file
        metadata: Dictionary containing file metadata
        
    This function handles approved LinkedIn post actions by
    logging the approval and triggering the post.
    """
    print("[APPROVED] Ready to post on LinkedIn")
    
    # Log the approval
    log_action("linkedin_post_approved", {
        "approved_by": "human",
        "result": "ready_to_post"
    })
    
    # Note: The actual posting is handled by linkedin_poster.py
    # which monitors the Approved folder
    # We just move it to Done after logging
    move_to_done(file_path, "approved")


def process_payment_approval(file_path: Path, metadata: dict):
    """
    Process an approved payment action.
    
    Args:
        file_path: Path object pointing to the approved payment file
        metadata: Dictionary containing file metadata
        
    This function handles approved payment actions by logging
    the approval details for processing.
    """
    # Extract payment details
    amount = metadata.get("amount", "unknown")
    recipient = metadata.get("recipient", "unknown")
    
    print(f"[APPROVED] Payment of ${amount} to {recipient} authorized")
    
    # Log the approval
    log_action("payment_approved", {
        "amount": amount,
        "recipient": recipient,
        "approved_by": "human",
        "result": "authorized"
    })
    
    # Move to Done folder
    move_to_done(file_path, "approved")


def process_general_approval(file_path: Path, metadata: dict):
    """
    Process a general approved action (unknown type).
    
    Args:
        file_path: Path object pointing to the approved file
        metadata: Dictionary containing file metadata
        
    This function handles approved actions of unknown or general
    types by logging and moving to Done.
    """
    action_type = metadata.get("type", "unknown")
    
    print(f"[APPROVED] Action type '{action_type}' authorized")
    
    # Log the approval
    log_action("general_approved", {
        "type": action_type,
        "approved_by": "human",
        "result": "authorized"
    })
    
    # Move to Done folder
    move_to_done(file_path, "approved")


def process_approved_files():
    """
    Process all files in the Approved folder.
    
    This function scans the Approved folder, reads each file's
    type from metadata, and triggers the appropriate handler
    for each file type.
    """
    approved_files = get_files_in_folder(APPROVED_FOLDER)
    
    if not approved_files:
        return
    
    for file_path in approved_files:
        print(f"[INFO] Processing approval: {file_path.name}")
        
        # Read file metadata
        metadata = read_file_metadata(file_path)
        
        # Get the action type
        action_type = metadata.get("type", "general")
        
        # Route to appropriate handler based on type
        if "email" in action_type.lower():
            process_email_approval(file_path, metadata)
        elif "linkedin" in action_type.lower() or "post" in action_type.lower():
            process_linkedin_post_approval(file_path, metadata)
        elif "payment" in action_type.lower():
            process_payment_approval(file_path, metadata)
        else:
            process_general_approval(file_path, metadata)


def process_rejected_files():
    """
    Process all files in the Rejected folder.
    
    This function scans the Rejected folder, logs each rejection,
    and moves the files to Done folder with rejected status.
    """
    rejected_files = get_files_in_folder(REJECTED_FOLDER)
    
    if not rejected_files:
        return
    
    for file_path in rejected_files:
        print(f"[INFO] Processing rejection: {file_path.name}")
        
        # Read file metadata
        metadata = read_file_metadata(file_path)
        
        # Get the action type
        action_type = metadata.get("type", "unknown")
        
        print(f"[REJECTED] Action cancelled by human: {action_type}")
        
        # Log the rejection
        log_action("action_rejected", {
            "type": action_type,
            "rejected_by": "human",
            "result": "cancelled"
        })
        
        # Move to Done folder with rejected status
        move_to_done(file_path, "rejected")


def count_folder_stats():
    """
    Count files in various folders for dashboard stats.
    
    Returns:
        Dictionary with counts for each folder
        
    This function counts pending, approved, rejected, and done
    files to provide statistics for the dashboard.
    """
    needs_action_folder = ROOT_DIR / "Needs_Action"
    
    stats = {
        "pending": len(get_files_in_folder(needs_action_folder)),
        "approved": len(get_files_in_folder(APPROVED_FOLDER)),
        "rejected": len(get_files_in_folder(REJECTED_FOLDER)),
        "done": len(get_files_in_folder(DONE_FOLDER))
    }
    
    return stats


def update_dashboard():
    """
    Update the Dashboard.md file with approval/rejection activity.
    
    This function updates the dashboard with current stats and
    adds a new row in the Recent Activity table for approvals
    and rejections that were processed.
    """
    try:
        # Get current counts
        stats = count_folder_stats()
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Determine status based on pending tasks
        if stats["pending"] == 0:
            status = "ALL CLEAR 🟢"
        else:
            status = "NEEDS ATTENTION 🔴"
        
        # Read current dashboard content
        if DASHBOARD_FILE.exists():
            content = DASHBOARD_FILE.read_text(encoding="utf-8")
        else:
            # Create basic dashboard if it doesn't exist
            content = """---
last_updated: 
status: ALL CLEAR
pending_tasks: 0
---

# AI Employee Dashboard

## Status
🟢 ALL CLEAR — No pending tasks

## Pending Tasks
- None

## Recent Activity
| Time | Action | File | Status |
|------|--------|------|--------|
| -- | -- | -- | -- |

## Quick Stats
- Files Processed Today: 0
- Files in Needs_Action: 0
- Files in Done: 0

---
*Auto-updated by orchestrator.py*
"""
        
        # Update frontmatter
        lines = content.split('\n')
        new_lines = []
        in_frontmatter = False
        frontmatter_done = False
        
        for line in lines:
            if line.strip() == '---' and not in_frontmatter:
                in_frontmatter = True
                new_lines.append(line)
            elif line.strip() == '---' and in_frontmatter and not frontmatter_done:
                frontmatter_done = True
                new_lines.append(f"last_updated: {current_time}")
                new_lines.append(f"status: {status}")
                new_lines.append(f"pending_tasks: {stats['pending']}")
                new_lines.append(line)
            elif in_frontmatter and not frontmatter_done:
                # Skip old frontmatter values
                if line.startswith('last_updated:') or line.startswith('status:') or line.startswith('pending_tasks:'):
                    continue
                new_lines.append(line)
            else:
                new_lines.append(line)
        
        content = '\n'.join(new_lines)
        
        # Add activity row for approvals/rejections
        time_short = datetime.now().strftime("%H:%M")
        activity_rows = []
        
        if stats["approved"] > 0:
            activity_rows.append(f"| {time_short} | Approved | Multiple files | ✅ Done |")
        if stats["rejected"] > 0:
            activity_rows.append(f"| {time_short} | Rejected | Multiple files | ❌ Cancelled |")
        
        # Find the Recent Activity table and add new rows
        if activity_rows:
            content_lines = content.split('\n')
            new_content_lines = []
            table_header_found = False
            
            for line in content_lines:
                new_content_lines.append(line)
                if "| Time | Action | File | Status |" in line:
                    table_header_found = True
                elif table_header_found and line.startswith("|------|"):
                    # Add new rows after the separator
                    for row in activity_rows:
                        new_content_lines.append(row)
                    table_header_found = False  # Only add once per cycle
            
            content = '\n'.join(new_content_lines)
        
        # Write updated dashboard
        DASHBOARD_FILE.write_text(content, encoding="utf-8")
        
    except Exception as e:
        print(f"[ERROR] Failed to update dashboard: {e}")


def run_cycle():
    """
    Run one complete monitoring cycle.
    
    This function executes one full cycle of checking both
    Approved and Rejected folders and processing any files found.
    """
    # Process approved files
    process_approved_files()
    
    # Process rejected files
    process_rejected_files()
    
    # Update dashboard with current stats
    update_dashboard()


def main():
    """
    Main entry point for the approval watcher script.
    
    This function initializes the system, ensures all folders exist,
    and runs the monitoring loop every 10 seconds until interrupted.
    It handles keyboard interrupts gracefully.
    """
    print("=" * 50)
    print("AI Employee - Approval Watcher")
    print("=" * 50)
    print(f"[INFO] Checking Approved/ and Rejected/ every {CHECK_INTERVAL} seconds")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    # Ensure all folders exist
    ensure_folders_exist()
    
    try:
        # Run the first cycle immediately
        run_cycle()
        
        # Continue running in a loop
        while True:
            time.sleep(CHECK_INTERVAL)
            run_cycle()
            
    except KeyboardInterrupt:
        # Handle graceful shutdown on Ctrl+C
        print("\n[INFO] Stopping approval watcher...")
    
    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
