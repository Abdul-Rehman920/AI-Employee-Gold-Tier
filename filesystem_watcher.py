"""
Filesystem Watcher for AI Employee System

This script monitors the Inbox folder for new files and automatically
creates action markdown files in the Needs_Action folder.
"""

import os
import time
from datetime import datetime
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
INBOX_FOLDER = ROOT_DIR / "Inbox"
NEEDS_ACTION_FOLDER = ROOT_DIR / "Needs_Action"


class InboxEventHandler(FileSystemEventHandler):
    """
    Handles file system events in the Inbox folder.
    
    This class is triggered when new files are created or moved into
    the Inbox folder. It creates corresponding action markdown files
    in the Needs_Action folder.
    """
    
    def on_created(self, event):
        """
        Called when a file or directory is created in the watched folder.
        
        Args:
            event: FileSystemEvent object containing information about the created item
            
        This method filters for files only (not directories), waits briefly
        to ensure the file is fully written, then creates an action markdown
        file for the new file.
        """
        # Skip directories - we only care about files
        if event.is_directory:
            return
        
        # Get the path of the newly created file
        file_path = Path(event.src_path)
        
        # Wait a moment to ensure file is fully written
        time.sleep(0.5)
        
        try:
            # Create the action markdown file for this new file
            create_action_file(file_path)
            print(f"[DETECTED] New file detected: {file_path.name}")
        except Exception as e:
            # Handle any errors gracefully and log them
            print(f"[ERROR] Failed to process file {file_path.name}: {e}")


def get_file_size_kb(file_path: Path) -> float:
    """
    Get the size of a file in kilobytes.
    
    Args:
        file_path: Path object pointing to the file
        
    Returns:
        File size in KB rounded to 2 decimal places
        
    This function reads the file size in bytes and converts it to KB.
    If the file doesn't exist or can't be accessed, returns 0.0.
    """
    try:
        size_bytes = file_path.stat().st_size
        size_kb = size_bytes / 1024
        return round(size_kb, 2)
    except (OSError, FileNotFoundError):
        return 0.0


def create_action_file(file_path: Path) -> None:
    """
    Create a markdown action file in the Needs_Action folder.
    
    Args:
        file_path: Path object pointing to the newly detected file
        
    Returns:
        None
        
    This function generates a markdown file with metadata about the
    detected file, including its name, size, type, and detection time.
    The action file is saved in the Needs_Action folder with a
    standardized naming convention.
    """
    # Ensure the Needs_Action folder exists
    NEEDS_ACTION_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Get file details
    filename = file_path.name
    file_extension = file_path.suffix.lstrip('.') or "unknown"
    file_size = get_file_size_kb(file_path)
    detected_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Generate the action filename
    action_filename = f"ACTION_{filename}_{timestamp}.md"
    action_path = NEEDS_ACTION_FOLDER / action_filename
    
    # Create the markdown content
    content = f"""---
type: file_drop
original_file: {filename}
file_size: {file_size}
detected_at: {detected_at}
status: pending
priority: normal
---

# Action Required: {filename}

## File Details
- Name: {filename}
- Size: {file_size} KB
- Type: {file_extension}
- Dropped at: {detected_at}

## Suggested Actions
- [ ] Review file contents
- [ ] Categorize this file
- [ ] Move to appropriate folder

## Notes
Waiting for AI Employee to process...
"""
    
    # Write the action file
    with open(action_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"[CREATED] Action file created: {action_filename}")


def setup_watcher():
    """
    Set up and start the filesystem watcher on the Inbox folder.
    
    Returns:
        Observer object that is actively watching the folder
        
    This function initializes the watchdog Observer with the
    InboxEventHandler and starts monitoring the Inbox folder.
    It also ensures the Inbox folder exists before starting.
    """
    # Ensure the Inbox folder exists
    INBOX_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Create the event handler
    event_handler = InboxEventHandler()
    
    # Create and configure the observer
    observer = Observer()
    observer.schedule(event_handler, str(INBOX_FOLDER), recursive=False)
    
    # Start the observer
    observer.start()
    
    return observer


def main():
    """
    Main entry point for the filesystem watcher script.
    
    This function initializes the watcher, displays startup information,
    and keeps the script running until interrupted by the user.
    It handles keyboard interrupts gracefully.
    """
    print("=" * 50)
    print("AI Employee - Filesystem Watcher")
    print("=" * 50)
    print(f"[INFO] Watching folder: {INBOX_FOLDER}")
    print("[INFO] Press Ctrl+C to stop watching...")
    print("=" * 50)
    
    try:
        # Set up and start the watcher
        observer = setup_watcher()
        
        # Keep the script running
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        # Handle graceful shutdown on Ctrl+C
        print("\n[INFO] Stopping filesystem watcher...")
        observer.stop()
    
    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise
    
    finally:
        # Ensure the observer is stopped
        observer.join()
        print("[INFO] Filesystem watcher stopped.")


if __name__ == "__main__":
    main()
