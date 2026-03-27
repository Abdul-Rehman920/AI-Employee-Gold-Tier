"""
Orchestrator for AI Employee System

This script runs a continuous loop that scans the Needs_Action folder,
processes pending files, moves them to Done, logs actions, and updates
the dashboard every 60 seconds.
"""

import json
import shutil
import time
from datetime import datetime
from pathlib import Path


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
NEEDS_ACTION_FOLDER = ROOT_DIR / "Needs_Action"
DONE_FOLDER = ROOT_DIR / "Done"
LOGS_FOLDER = ROOT_DIR / "Logs"
DASHBOARD_FILE = ROOT_DIR / "Dashboard.md"
PENDING_APPROVAL_FOLDER = ROOT_DIR / "Pending_Approval"

# Loop interval in seconds (Bronze tier)
LOOP_INTERVAL = 60

# Approval check interval in seconds (Silver tier)
APPROVAL_CHECK_INTERVAL = 30


def ensure_folders_exist():
    """
    Ensure all required folders exist, creating them if necessary.

    This function checks for the existence of Needs_Action, Done, and
    Logs folders. If any folder doesn't exist, it creates it with
    parent directories as needed.
    """
    NEEDS_ACTION_FOLDER.mkdir(parents=True, exist_ok=True)
    DONE_FOLDER.mkdir(parents=True, exist_ok=True)
    LOGS_FOLDER.mkdir(parents=True, exist_ok=True)
    PENDING_APPROVAL_FOLDER.mkdir(parents=True, exist_ok=True)


def get_pending_files():
    """
    Scan the Needs_Action folder for pending markdown files.
    
    Returns:
        List of Path objects for each pending .md file
        
    This function reads all .md files in the Needs_Action folder
    and checks if they have "status: pending" in their frontmatter.
    Only files with pending status are returned for processing.
    """
    pending_files = []
    
    # Check if folder exists
    if not NEEDS_ACTION_FOLDER.exists():
        return pending_files
    
    # Scan all markdown files
    for md_file in NEEDS_ACTION_FOLDER.glob("*.md"):
        try:
            # Read file content to check status
            content = md_file.read_text(encoding='utf-8')
            
            # Check if status is pending in frontmatter
            if "status: pending" in content:
                pending_files.append(md_file)
        except Exception as e:
            # Log error but continue processing other files
            print(f"[ERROR] Failed to read {md_file.name}: {e}")
    
    return pending_files


def process_file(file_path: Path) -> bool:
    """
    Process a single pending file by updating its status and metadata.
    
    Args:
        file_path: Path object pointing to the pending markdown file
        
    Returns:
        True if processing succeeded, False otherwise
        
    This function reads the file content, changes status from pending
    to processed, adds the processed_at timestamp, and writes the
    updated content back to the file.
    """
    try:
        # Read current content
        content = file_path.read_text(encoding='utf-8')
        
        # Get current datetime
        current_datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Replace status: pending with status: processed
        content = content.replace("status: pending", "status: processed")
        
        # Add processed_at line after detected_at or status line
        if "processed_at:" not in content:
            # Find the status line and add processed_at after it
            if "status: processed" in content:
                content = content.replace(
                    "status: processed",
                    f"status: processed\nprocessed_at: {current_datetime}"
                )
        
        # Write updated content back to file
        file_path.write_text(content, encoding='utf-8')
        
        print(f"Processing: {file_path.name}")
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to process {file_path.name}: {e}")
        return False


def move_to_done(file_path: Path) -> bool:
    """
    Move a processed file from Needs_Action to Done folder.
    
    Args:
        file_path: Path object pointing to the file to move
        
    Returns:
        True if move succeeded, False otherwise
        
    This function moves the file to the Done folder, preserving
    the original filename. If a file with the same name already
    exists in Done, it appends a timestamp to avoid overwriting.
    """
    try:
        # Ensure Done folder exists
        DONE_FOLDER.mkdir(parents=True, exist_ok=True)
        
        # Destination path
        dest_path = DONE_FOLDER / file_path.name
        
        # Handle name conflicts by adding timestamp
        if dest_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest_path = DONE_FOLDER / f"{file_path.stem}_{timestamp}{file_path.suffix}"
        
        # Move the file
        shutil.move(str(file_path), str(dest_path))
        print(f"[MOVED] {file_path.name} -> Done folder")
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to move {file_path.name}: {e}")
        return False


def log_action(filename: str, result: str):
    """
    Append an action log entry to the daily log file.
    
    Args:
        filename: Name of the file that was processed
        result: Result of the processing (success/failure)
        
    This function creates or appends to a JSON log file named
    with the current date (YYYY-MM-DD.json) in the Logs folder.
    Each entry includes timestamp, action type, filename, and result.
    """
    # Get today's log file path
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOGS_FOLDER / f"{today}.json"
    
    # Create log entry
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": "file_processed",
        "filename": filename,
        "result": result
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


def count_pending_files():
    """
    Count the number of pending files in Needs_Action folder.
    
    Returns:
        Integer count of pending files
        
    This function scans all .md files in Needs_Action and counts
    how many have "status: pending" in their content.
    """
    count = 0
    
    if not NEEDS_ACTION_FOLDER.exists():
        return count
    
    for md_file in NEEDS_ACTION_FOLDER.glob("*.md"):
        try:
            content = md_file.read_text(encoding='utf-8')
            if "status: pending" in content:
                count += 1
        except Exception:
            # Skip files that can't be read
            pass
    
    return count


def update_dashboard(processed_files: list):
    """
    Update the Dashboard.md file with current status and activity.
    
    Args:
        processed_files: List of filenames that were processed in this cycle
        
    This function updates the dashboard with:
    - Current timestamp in last_updated
    - Status based on pending tasks count (ALL CLEAR or NEEDS ATTENTION)
    - pending_tasks count from Needs_Action folder
    - New rows in Recent Activity table for processed files
    """
    try:
        # Get current counts
        pending_count = count_pending_files()
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Determine status based on pending tasks
        if pending_count == 0:
            status = "ALL CLEAR 🟢"
        else:
            status = "NEEDS ATTENTION 🔴"
        
        # Read current dashboard content
        if DASHBOARD_FILE.exists():
            content = DASHBOARD_FILE.read_text(encoding='utf-8')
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
                new_lines.append(f"pending_tasks: {pending_count}")
                new_lines.append(line)
            elif in_frontmatter and not frontmatter_done:
                # Skip old frontmatter values, we'll add new ones
                if line.startswith('last_updated:') or line.startswith('status:') or line.startswith('pending_tasks:'):
                    continue
                new_lines.append(line)
            else:
                new_lines.append(line)
        
        content = '\n'.join(new_lines)
        
        # Update Recent Activity table
        if processed_files:
            time_short = datetime.now().strftime("%H:%M")
            activity_rows = []
            
            for filename in processed_files:
                activity_rows.append(f"| {time_short} | Processed | {filename} | ✅ Done |")
            
            # Find the Recent Activity table and add new rows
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
        DASHBOARD_FILE.write_text(content, encoding='utf-8')
        print(f"[DASHBOARD] Updated: {pending_count} pending tasks, status: {status}")
        
    except Exception as e:
        print(f"[ERROR] Failed to update dashboard: {e}")


def check_approval_folder():
    """
    Check the Pending_Approval folder for items awaiting human approval.

    This function scans the Pending_Approval folder every 30 seconds,
    counts pending approvals, lists each file name, and updates the
    dashboard with the pending approval count.
    """
    if not PENDING_APPROVAL_FOLDER.exists():
        return 0

    # Get all markdown files in Pending_Approval
    pending_files = list(PENDING_APPROVAL_FOLDER.glob("*.md"))

    if pending_files:
        print(f"[PENDING] {len(pending_files)} item(s) waiting for your approval:")
        for file_path in pending_files:
            print(f"  - {file_path.name}")
    else:
        print("[INFO] No pending approvals")

    return len(pending_files)


def get_log_stats():
    """
    Get statistics from log files for the weekly stats section.

    Returns:
        Dictionary with counts for each action type

    This function reads all JSON log files and counts actions by type
    to provide weekly statistics for the dashboard.
    """
    stats = {
        "emails_processed": 0,
        "whatsapp_messages": 0,
        "linkedin_posts": 0,
        "files_processed": 0
    }

    if not LOGS_FOLDER.exists():
        return stats

    # Read all log files
    for log_file in LOGS_FOLDER.glob("*.json"):
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                logs = json.load(f)

            for entry in logs:
                action = entry.get("action", "").lower()

                if "email" in action:
                    stats["emails_processed"] += 1
                elif "whatsapp" in action:
                    stats["whatsapp_messages"] += 1
                elif "linkedin" in action:
                    stats["linkedin_posts"] += 1
                elif "file" in action:
                    stats["files_processed"] += 1

        except Exception:
            # Skip files that can't be read
            pass

    return stats


def get_recent_activity_from_logs(limit: int = 10) -> list:
    """
    Get recent activity entries from log files.

    Args:
        limit: Maximum number of recent entries to return

    Returns:
        List of dictionaries containing recent activity

    This function reads all JSON log files, sorts entries by timestamp,
    and returns the most recent entries for the dashboard activity table.
    """
    all_entries = []

    if not LOGS_FOLDER.exists():
        return all_entries

    # Read all log files
    for log_file in LOGS_FOLDER.glob("*.json"):
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                logs = json.load(f)

            for entry in logs:
                all_entries.append(entry)

        except Exception:
            pass

    # Sort by timestamp (newest first)
    all_entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    # Return limited number of entries
    return all_entries[:limit]


def update_dashboard_silver(processed_files: list = None):
    """
    Update the Dashboard.md file with Silver tier information.

    Args:
        processed_files: List of filenames that were processed in this cycle

    This function updates the dashboard with:
    - Current timestamp in last_updated
    - Status based on pending tasks count (ALL CLEAR or NEEDS ATTENTION)
    - pending_tasks count from Needs_Action folder
    - pending_approvals count from Pending_Approval folder
    - List of pending approval files
    - Active watchers status
    - Recent activity from logs (last 10 actions)
    - Weekly stats from logs
    """
    if processed_files is None:
        processed_files = []

    try:
        # Get current counts
        pending_count = count_pending_files()
        approval_count = check_approval_folder()
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Determine status based on pending tasks and approvals
        if pending_count == 0 and approval_count == 0:
            status = "ALL CLEAR 🟢"
        else:
            status = "NEEDS ATTENTION 🔴"

        # Get log statistics
        log_stats = get_log_stats()

        # Get recent activity from logs
        recent_activity = get_recent_activity_from_logs(limit=10)

        # Get list of pending approval files
        pending_approvals_list = []
        if PENDING_APPROVAL_FOLDER.exists():
            for file_path in PENDING_APPROVAL_FOLDER.glob("*.md"):
                pending_approvals_list.append(file_path.name)

        # Read current dashboard content
        if DASHBOARD_FILE.exists():
            content = DASHBOARD_FILE.read_text(encoding='utf-8')
        else:
            # Create Silver tier dashboard if it doesn't exist
            content = """---
last_updated:
status: ALL CLEAR
pending_tasks: 0
pending_approvals: 0
---

# AI Employee Dashboard — Silver Tier

## Status
🟢 ALL CLEAR — No pending tasks

## Pending Approvals ⚠️
- None

## Pending Tasks
0 files in Needs_Action

## Active Watchers
- 📁 File System Watcher: Running
- 📧 Gmail Watcher: Running
- 💬 WhatsApp Watcher: Running
- 💼 LinkedIn Poster: Running

## Recent Activity
| Time | Type | Action | Status |
|------|------|--------|--------|
| -- | -- | -- | -- |

## Weekly Stats
- Emails Processed: 0
- WhatsApp Messages: 0
- LinkedIn Posts: 0
- Files Processed: 0

---
*Auto-updated by orchestrator.py*
"""

        # Build new dashboard content
        new_content = f"""---
last_updated: {current_time}
status: {status}
pending_tasks: {pending_count}
pending_approvals: {approval_count}
---

# AI Employee Dashboard — Silver Tier

## Status
{status}

## Pending Approvals ⚠️
"""

        # Add pending approvals list
        if pending_approvals_list:
            for filename in pending_approvals_list:
                new_content += f"- 📄 {filename}\n"
        else:
            new_content += "- None\n"

        new_content += f"""
## Pending Tasks
{pending_count} files in Needs_Action

## Active Watchers
- 📁 File System Watcher: Running
- 📧 Gmail Watcher: Running
- 💬 WhatsApp Watcher: Running
- 💼 LinkedIn Poster: Running

## Recent Activity
| Time | Type | Action | Status |
|------|------|--------|--------|
"""

        # Add recent activity from logs
        if recent_activity:
            for entry in recent_activity:
                timestamp = entry.get("timestamp", "--")[:16] if entry.get("timestamp") else "--"
                action = entry.get("action", "unknown")
                filename = entry.get("filename", "--")
                result = entry.get("result", "unknown")

                # Format status icon
                if result == "success":
                    status_icon = "✅"
                elif result == "failed" or result == "cancelled":
                    status_icon = "❌"
                else:
                    status_icon = "⏳"

                new_content += f"| {timestamp} | {action} | {filename} | {status_icon} |\n"
        else:
            new_content += "| -- | -- | -- | -- |\n"

        # Add weekly stats
        new_content += f"""
## Weekly Stats
- Emails Processed: {log_stats['emails_processed']}
- WhatsApp Messages: {log_stats['whatsapp_messages']}
- LinkedIn Posts: {log_stats['linkedin_posts']}
- Files Processed: {log_stats['files_processed']}

---
*Auto-updated by orchestrator.py*
"""

        # Write updated dashboard
        DASHBOARD_FILE.write_text(new_content, encoding='utf-8')
        print(f"[DASHBOARD] Updated: {pending_count} pending tasks, {approval_count} pending approvals, status: {status}")

    except Exception as e:
        print(f"[ERROR] Failed to update dashboard: {e}")


def run_cycle():
    """
    Run one complete processing cycle (Bronze tier).

    This function executes one full cycle of:
    1. Scanning for pending files
    2. Processing each pending file
    3. Moving processed files to Done
    4. Logging each action
    5. Updating the dashboard (Silver tier)

    Returns:
        List of filenames that were processed in this cycle
    """
    print(f"\n[CYCLE] Starting processing cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Get all pending files
    pending_files = get_pending_files()
    processed_files = []

    if not pending_files:
        print("[INFO] No pending files to process")
    else:
        print(f"[INFO] Found {len(pending_files)} pending file(s)")

        # Process each pending file
        for file_path in pending_files:
            # Process the file (update status)
            if process_file(file_path):
                # Move to Done folder
                if move_to_done(file_path):
                    # Log the action
                    log_action(file_path.name, "success")
                    processed_files.append(file_path.name)
                else:
                    log_action(file_path.name, "move_failed")
            else:
                log_action(file_path.name, "process_failed")

    # Update dashboard with Silver tier features
    update_dashboard_silver(processed_files)

    return processed_files


def run_silver_cycle():
    """
    Run one Silver tier monitoring cycle.

    This function executes a lightweight cycle that:
    1. Checks the Pending_Approval folder
    2. Updates the dashboard with current stats

    This runs more frequently (every 30 seconds) than the Bronze cycle.
    """
    # Check approval folder and update dashboard
    update_dashboard_silver()


def main():
    """
    Main entry point for the orchestrator script.

    This function initializes the system, ensures all folders exist,
    and runs the processing loop every 60 seconds until interrupted.
    It also runs Silver tier approval checks every 30 seconds.
    It handles keyboard interrupts gracefully.
    """
    print("=" * 50)
    print("AI Employee - Orchestrator (Silver Tier)")
    print("=" * 50)
    print(f"[INFO] Bronze tier: Checking Needs_Action every {LOOP_INTERVAL} seconds")
    print(f"[INFO] Silver tier: Checking Approvals every {APPROVAL_CHECK_INTERVAL} seconds")
    print(f"[INFO] Press Ctrl+C to stop...")
    print("=" * 50)

    # Ensure all folders exist
    ensure_folders_exist()

    try:
        # Track timing for Bronze and Silver cycles
        last_bronze_cycle = 0
        last_silver_cycle = 0

        # Run initial cycles
        print("\n[INFO] Running initial Bronze tier cycle...")
        run_cycle()

        print("[INFO] Running initial Silver tier cycle...")
        run_silver_cycle()

        # Continue running in a loop with different intervals
        while True:
            current_time = time.time()

            # Run Silver tier cycle every APPROVAL_CHECK_INTERVAL seconds
            if current_time - last_silver_cycle >= APPROVAL_CHECK_INTERVAL:
                run_silver_cycle()
                last_silver_cycle = current_time

            # Run Bronze tier cycle every LOOP_INTERVAL seconds
            if current_time - last_bronze_cycle >= LOOP_INTERVAL:
                run_cycle()
                last_bronze_cycle = current_time

            # Sleep for a short time to avoid busy waiting
            time.sleep(1)

    except KeyboardInterrupt:
        # Handle graceful shutdown on Ctrl+C
        print("\n[INFO] Stopping orchestrator...")

    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
