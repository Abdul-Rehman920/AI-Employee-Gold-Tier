"""
Ralph Loop - Autonomous Task Completion System

"The Ralph Wiggum" autonomous loop — keeps working on a task
until it is completely done. Named after the Simpsons character
who keeps trying until he succeeds.

This script runs a continuous loop that processes files in the
Needs_Action folder until all tasks are complete.
"""

import argparse
import json
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
NEEDS_ACTION_FOLDER = ROOT_DIR / "Needs_Action"
DONE_FOLDER = ROOT_DIR / "Done"
LOGS_FOLDER = ROOT_DIR / "Logs"
STATE_FILE = ROOT_DIR / "ralph_state.json"

# Loop configuration
MAX_ITERATIONS = 10
CHECK_INTERVAL = 30  # seconds between iterations

# Completion token to signal task is done
COMPLETION_TOKEN = "TASK_COMPLETE"


def ensure_folders_exist():
    """
    Ensure all required folders exist, creating them if necessary.
    
    This function checks for the existence of Needs_Action, Done,
    and Logs folders. If any folder doesn't exist, it creates it.
    """
    NEEDS_ACTION_FOLDER.mkdir(parents=True, exist_ok=True)
    DONE_FOLDER.mkdir(parents=True, exist_ok=True)
    LOGS_FOLDER.mkdir(parents=True, exist_ok=True)


def create_initial_state(task_description: str) -> dict:
    """
    Create the initial task state file.
    
    Args:
        task_description: Description of the task to complete
        
    Returns:
        Dictionary containing the initial state
        
    This function initializes the ralph_state.json file with
    the task details and sets status to in_progress.
    """
    state = {
        "task": task_description,
        "status": "in_progress",
        "iteration": 0,
        "max_iterations": MAX_ITERATIONS,
        "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "completion_token": COMPLETION_TOKEN,
        "history": []
    }
    
    # Save initial state
    save_state(state)
    
    return state


def load_state() -> dict:
    """
    Load the current task state from file.
    
    Returns:
        Dictionary containing current state or default state
        
    This function reads ralph_state.json and returns its contents.
    If the file doesn't exist, returns a default empty state.
    """
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load state: {e}")
    
    # Return default state if file doesn't exist
    return {
        "task": "",
        "status": "not_started",
        "iteration": 0,
        "max_iterations": MAX_ITERATIONS,
        "started_at": "",
        "completion_token": COMPLETION_TOKEN,
        "history": []
    }


def save_state(state: dict):
    """
    Save the current task state to file.
    
    Args:
        state: Dictionary containing current state
        
    This function writes the state dictionary to ralph_state.json
    with proper formatting for readability.
    """
    try:
        with open(STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save state: {e}")


def get_pending_files() -> list:
    """
    Get all pending files in the Needs_Action folder.
    
    Returns:
        List of Path objects for pending files
        
    This function scans the Needs_Action folder for all .md files
    that have "status: pending" in their content.
    """
    pending_files = []
    
    if not NEEDS_ACTION_FOLDER.exists():
        return pending_files
    
    for md_file in NEEDS_ACTION_FOLDER.glob("*.md"):
        try:
            content = md_file.read_text(encoding='utf-8')
            
            # Check if status is pending
            if "status: pending" in content:
                pending_files.append(md_file)
        except Exception:
            # Skip files that can't be read
            pass
    
    return pending_files


def process_file(file_path: Path) -> dict:
    """
    Process a single pending file.
    
    Args:
        file_path: Path object pointing to the file to process
        
    Returns:
        Dictionary with processing result
        
    This function reads the file content, determines what action
    is needed, processes it, and moves it to Done folder.
    """
    result = {
        "filename": file_path.name,
        "success": False,
        "action": "unknown",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    
    try:
        # Read file content
        content = file_path.read_text(encoding='utf-8')
        
        # Determine file type and action needed
        file_type = "unknown"
        if "type: email" in content:
            file_type = "email"
            result["action"] = "Process email response"
        elif "type: whatsapp" in content:
            file_type = "whatsapp"
            result["action"] = "Handle WhatsApp message"
        elif "type: file_drop" in content:
            file_type = "file"
            result["action"] = "Process dropped file"
        elif "type: social_post" in content:
            file_type = "social"
            result["action"] = "Handle social media post"
        elif "type: twitter" in content:
            file_type = "twitter"
            result["action"] = "Process Twitter post"
        elif "type: linkedin" in content:
            file_type = "linkedin"
            result["action"] = "Handle LinkedIn post"
        else:
            result["action"] = "General task processing"
        
        # Print what action is needed
        print(f"[RALPH] Processing: {file_path.name}")
        print(f"[RALPH]   Type: {file_type}")
        print(f"[RALPH]   Action: {result['action']}")
        
        # Update status to processed
        if "status: pending" in content:
            content = content.replace("status: pending", "status: processed")
            
            # Add processed_at timestamp if not present
            if "processed_at:" not in content:
                content = content.replace(
                    "status: processed",
                    f"status: processed\nprocessed_at: {result['timestamp']}"
                )
            
            # Write updated content
            file_path.write_text(content, encoding='utf-8')
        
        # Ensure Done folder exists
        DONE_FOLDER.mkdir(parents=True, exist_ok=True)
        
        # Move to Done folder
        dest_path = DONE_FOLDER / file_path.name
        
        # Handle name conflicts
        if dest_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest_path = DONE_FOLDER / f"{file_path.stem}_{timestamp}{file_path.suffix}"
        
        shutil.move(str(file_path), str(dest_path))
        
        result["success"] = True
        result["destination"] = dest_path.name
        
        print(f"[RALPH]   ✅ Moved to Done/")
        
    except Exception as e:
        result["error"] = str(e)
        print(f"[RALPH]   ❌ Error: {e}")
    
    return result


def check_task_complete(state: dict, pending_count: int) -> bool:
    """
    Check if the task is complete.
    
    Args:
        state: Current task state dictionary
        pending_count: Number of pending files remaining
        
    Returns:
        True if task is complete, False otherwise
        
    This function determines if all work is done by checking
    if there are any pending files remaining.
    """
    # Task is complete if no pending files remain
    return pending_count == 0


def run_iteration(state: dict) -> dict:
    """
    Run one iteration of the task loop.
    
    Args:
        state: Current task state dictionary
        
    Returns:
        Updated state dictionary
        
    This function processes all pending files in one iteration
    and updates the state with results.
    """
    # Increment iteration counter
    state["iteration"] += 1
    iteration_num = state["iteration"]
    
    print(f"[RALPH] Iteration {iteration_num}/{state['max_iterations']}")
    
    # Get pending files
    pending_files = get_pending_files()
    pending_count = len(pending_files)
    
    print(f"[RALPH] Found {pending_count} pending file(s)")
    
    # Process each pending file
    files_processed = 0
    iteration_results = []
    
    for file_path in pending_files:
        result = process_file(file_path)
        iteration_results.append(result)
        if result["success"]:
            files_processed += 1
    
    # Record history
    history_entry = {
        "iteration": iteration_num,
        "files_processed": files_processed,
        "files_remaining": len(get_pending_files()),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "results": iteration_results
    }
    state["history"].append(history_entry)
    
    # Check if task is complete
    remaining = len(get_pending_files())
    
    if remaining == 0:
        state["status"] = "complete"
        print(f"[RALPH] ✅ {COMPLETION_TOKEN} - All tasks done!")
    else:
        print(f"[RALPH] {remaining} file(s) remaining, will retry in {CHECK_INTERVAL}s...")
    
    # Save updated state
    save_state(state)
    
    return state


def create_demo_files():
    """
    Create demo pending files for testing.
    
    This function creates 3 fake pending files in the Needs_Action
    folder to demonstrate the Ralph Loop functionality.
    """
    print("[RALPH] Creating demo files...")
    
    # Ensure folder exists
    NEEDS_ACTION_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Demo file 1: Email
    email_content = """---
type: email
from: client@example.com
subject: Project Update Request
received: 2026-03-28 10:00:00
priority: high
status: pending
---

# Email Response Needed

## From
client@example.com

## Subject
Project Update Request

## Message
Hi, can you please send me an update on the project status?

## Suggested Actions
- [ ] Reply with project status
- [ ] Schedule follow-up call
"""
    
    # Demo file 2: WhatsApp
    whatsapp_content = """---
type: whatsapp
from: John Doe
message_preview: Urgent: Need invoice for payment
received: 2026-03-28 11:30:00
keywords_found: urgent, invoice, payment
status: pending
priority: high
---

# WhatsApp Message — Action Required

## From
John Doe

## Message
Urgent: Need invoice for payment processing. Please send ASAP.

## Keywords Detected
urgent, invoice, payment

## Suggested Actions
- [ ] Create and send invoice
- [ ] Confirm payment details
"""
    
    # Demo file 3: File Drop
    file_drop_content = """---
type: file_drop
original_file: report.pdf
file_size: 256.5
detected_at: 2026-03-28 09:15:00
status: pending
priority: normal
---

# Action Required: report.pdf

## File Details
- Name: report.pdf
- Size: 256.5 KB
- Type: pdf
- Dropped at: 2026-03-28 09:15:00

## Suggested Actions
- [ ] Review file contents
- [ ] Categorize this file
- [ ] Move to appropriate folder
"""
    
    # Write demo files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    files = [
        (f"DEMO_EMAIL_{timestamp}.md", email_content),
        (f"DEMO_WHATSAPP_{timestamp}.md", whatsapp_content),
        (f"DEMO_FILEDROP_{timestamp}.md", file_drop_content)
    ]
    
    for filename, content in files:
        filepath = NEEDS_ACTION_FOLDER / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"[RALPH] Created: {filename}")
    
    print(f"[RALPH] ✅ Created 3 demo files in Needs_Action/")


def run_ralph_loop(task_description: str, demo_mode: bool = False):
    """
    Run the main Ralph Loop.
    
    Args:
        task_description: Description of the task to complete
        demo_mode: If True, create demo files first
        
    This function runs the autonomous loop that processes files
    until all tasks are complete or max iterations is reached.
    """
    print("=" * 50)
    print("RALPH LOOP - Autonomous Task Completion")
    print("=" * 50)
    print(f"[RALPH] Task: {task_description}")
    print(f"[RALPH] Max iterations: {MAX_ITERATIONS}")
    print(f"[RALPH] Check interval: {CHECK_INTERVAL} seconds")
    
    if demo_mode:
        print("[RALPH] 🎭 DEMO MODE - Creating test files")
        print("=" * 50)
        
        # Create demo files
        create_demo_files()
        print()
    
    print("[RALPH] Starting autonomous loop...")
    print("=" * 50)
    
    # Ensure folders exist
    ensure_folders_exist()
    
    # Create initial state
    state = create_initial_state(task_description)
    
    try:
        # Run the loop
        while state["iteration"] < state["max_iterations"]:
            # Run one iteration
            state = run_iteration(state)
            
            # Check if task is complete
            if state["status"] == "complete":
                print("=" * 50)
                print(f"[RALPH] ✅ Task completed in {state['iteration']} iteration(s)!")
                print(f"[RALPH] Started: {state['started_at']}")
                print(f"[RALPH] Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                print("=" * 50)
                return True
            
            # Wait before next iteration
            if state["iteration"] < state["max_iterations"]:
                time.sleep(CHECK_INTERVAL)
        
        # Max iterations reached
        print("=" * 50)
        print(f"[RALPH] ⚠️ Max iterations ({MAX_ITERATIONS}) reached")
        print(f"[RALPH] Task may not be fully complete")
        
        # Check remaining files
        remaining = len(get_pending_files())
        if remaining > 0:
            print(f"[RALPH] {remaining} file(s) still pending")
        
        print("=" * 50)
        return False
        
    except KeyboardInterrupt:
        print("\n[RALPH] ⚠️ Loop interrupted by user")
        state["status"] = "interrupted"
        save_state(state)
        return False
    
    except Exception as e:
        print(f"[RALPH] ❌ Error: {e}")
        state["status"] = "error"
        state["error"] = str(e)
        save_state(state)
        return False


def show_status():
    """
    Show current Ralph Loop status.
    
    This function reads the state file and displays the current
    task status in a formatted way.
    """
    state = load_state()
    
    print("=" * 50)
    print("RALPH LOOP - Current Status")
    print("=" * 50)
    print(f"Task: {state.get('task', 'No task')}")
    print(f"Status: {state.get('status', 'unknown')}")
    print(f"Iteration: {state.get('iteration', 0)}/{state.get('max_iterations', MAX_ITERATIONS)}")
    print(f"Started: {state.get('started_at', 'N/A')}")
    
    if state.get("history"):
        print("\nHistory:")
        for entry in state["history"]:
            print(f"  - Iteration {entry['iteration']}: {entry['files_processed']} files processed")
    
    print("=" * 50)


def main():
    """
    Main entry point for the Ralph Loop script.
    
    This function parses command line arguments and runs
    the appropriate action based on user input.
    """
    parser = argparse.ArgumentParser(
        description="Ralph Loop - Autonomous Task Completion System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python ralph_loop.py "Process all emails"
  python ralph_loop.py "Process all emails" --demo
  python ralph_loop.py --status
        """
    )
    
    parser.add_argument(
        "task",
        nargs="?",
        default="",
        help="Task description (e.g., 'Process all emails in Needs_Action folder')"
    )
    
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run in demo mode - creates fake pending files for testing"
    )
    
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show current Ralph Loop status"
    )
    
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset the state file and start fresh"
    )
    
    args = parser.parse_args()
    
    # Handle status command
    if args.status:
        show_status()
        return
    
    # Handle reset command
    if args.reset:
        if STATE_FILE.exists():
            STATE_FILE.unlink()
            print("[RALPH] State file reset")
        else:
            print("[RALPH] No state file to reset")
        return
    
    # Require task description for normal run
    if not args.task and not args.demo:
        parser.print_help()
        print("\n[ERROR] Please provide a task description or use --demo")
        sys.exit(1)
    
    # Use default task for demo mode
    task = args.task
    if args.demo and not task:
        task = "Demo task - process test files"
    
    # Run the Ralph Loop
    success = run_ralph_loop(task, demo_mode=args.demo)
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
