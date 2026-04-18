"""
CEO Briefing Generator for AI Employee System

This script generates a Weekly CEO Briefing every Sunday at 9:00 PM.
It analyzes logs, completed tasks, and system activity to provide
an executive summary for the past week.
"""

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path


# Get the root directory (where this script is located)
ROOT_DIR = Path(__file__).parent.resolve()
LOGS_FOLDER = ROOT_DIR / "Logs"
DONE_FOLDER = ROOT_DIR / "Done"
BRIEFINGS_FOLDER = ROOT_DIR / "Briefings"
DASHBOARD_FILE = ROOT_DIR / "Dashboard.md"
BUSINESS_GOALS_FILE = ROOT_DIR / "Business_Goals.md"
DASHBOARD_MD = ROOT_DIR / "Dashboard.md"
COMPANY_HANDBOOK = ROOT_DIR / "Company_Handbook.md"

# Check interval in seconds (1 hour)
CHECK_INTERVAL = 3600

# Briefing schedule: Sunday at 9:00 PM (21:00)
BRIEFING_DAY = 6  # Sunday (Monday=0, Sunday=6)
BRIEFING_HOUR = 21  # 9:00 PM


def ensure_folders_exist():
    """
    Ensure all required folders exist, creating them if necessary.
    
    This function checks for the existence of Briefings folder
    and creates it if it doesn't exist.
    """
    BRIEFINGS_FOLDER.mkdir(parents=True, exist_ok=True)


def get_date_range():
    """
    Get the date range for the past week (Monday to Sunday).
    
    Returns:
        Tuple of (monday_date, sunday_date) as datetime objects
        
    This function calculates the most recent complete week
    (Monday through Sunday) for the briefing period.
    """
    today = datetime.now()
    
    # Calculate days since last Monday
    days_since_monday = today.weekday()
    
    # Get last Monday
    last_monday = today - timedelta(days=days_since_monday, weeks=1)
    last_monday = last_monday.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Get last Sunday
    last_sunday = last_monday + timedelta(days=6)
    last_sunday = last_sunday.replace(hour=23, minute=59, second=59)
    
    return last_monday, last_sunday


def should_generate_briefing():
    """
    Check if it's time to generate the weekly briefing.
    
    Returns:
        True if it's Sunday between 9:00 PM and 10:00 PM, False otherwise
        
    This function checks the current day and time to determine
    if the briefing should be generated now.
    """
    now = datetime.now()
    
    # Check if today is Sunday
    if now.weekday() != BRIEFING_DAY:
        return False
    
    # Check if time is between 9:00 PM and 10:00 PM
    if now.hour == BRIEFING_HOUR:
        return True
    
    return False


def get_next_briefing_time():
    """
    Calculate when the next briefing will be generated.
    
    Returns:
        Datetime object for the next briefing time
        
    This function calculates the next Sunday at 9:00 PM for
    displaying when the next briefing will run.
    """
    now = datetime.now()
    days_until_sunday = (6 - now.weekday()) % 7
    
    # If today is Sunday but before 9 PM, next briefing is today
    if days_until_sunday == 0 and now.hour < BRIEFING_HOUR:
        next_briefing = now.replace(hour=BRIEFING_HOUR, minute=0, second=0, microsecond=0)
    else:
        # Otherwise, calculate days until Sunday
        next_briefing = now + timedelta(days=days_until_sunday)
        next_briefing = next_briefing.replace(hour=BRIEFING_HOUR, minute=0, second=0, microsecond=0)
        
        # If today is Sunday and we passed 9 PM, add a week
        if now.weekday() == BRIEFING_DAY and now.hour >= BRIEFING_HOUR:
            next_briefing += timedelta(days=7)
    
    return next_briefing


def read_logs_for_week(start_date: datetime, end_date: datetime) -> list:
    """
    Read all log files within the specified date range.
    
    Args:
        start_date: Start of the week (Monday)
        end_date: End of the week (Sunday)
        
    Returns:
        List of all log entries from the week
        
    This function reads all JSON log files in the Logs folder
    that fall within the briefing period.
    """
    all_entries = []
    
    if not LOGS_FOLDER.exists():
        return all_entries
    
    # Iterate through each day in the week
    current_date = start_date
    while current_date <= end_date:
        date_str = current_date.strftime("%Y-%m-%d")
        log_file = LOGS_FOLDER / f"{date_str}.json"
        
        if log_file.exists():
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    logs = json.load(f)
                    all_entries.extend(logs)
            except Exception as e:
                print(f"[WARNING] Failed to read log {log_file.name}: {e}")
        
        current_date += timedelta(days=1)
    
    return all_entries


def count_logs_by_type(log_entries: list) -> dict:
    """
    Count log entries by action type.
    
    Args:
        log_entries: List of log entry dictionaries
        
    Returns:
        Dictionary with counts for each action type
        
    This function categorizes and counts log entries by their
    action type (email, whatsapp, social media, files, etc.).
    """
    counts = {
        "emails_processed": 0,
        "whatsapp_messages": 0,
        "facebook_posts": 0,
        "instagram_posts": 0,
        "twitter_posts": 0,
        "linkedin_posts": 0,
        "files_processed": 0,
        "errors": 0,
        "approvals": 0,
        "rejections": 0
    }
    
    for entry in log_entries:
        action = entry.get("action", "").lower()
        result = entry.get("result", "").lower()
        
        # Count by action type
        if "email" in action:
            counts["emails_processed"] += 1
        elif "whatsapp" in action:
            counts["whatsapp_messages"] += 1
        elif "facebook" in action:
            counts["facebook_posts"] += 1
        elif "instagram" in action:
            counts["instagram_posts"] += 1
        elif "twitter" in action:
            counts["twitter_posts"] += 1
        elif "linkedin" in action:
            counts["linkedin_posts"] += 1
        elif "file" in action:
            counts["files_processed"] += 1
        elif "approval" in action:
            counts["approvals"] += 1
        elif "reject" in action:
            counts["rejections"] += 1
        
        # Count errors
        if result in ["failed", "error", "cancelled"]:
            counts["errors"] += 1
    
    return counts


def count_done_files() -> int:
    """
    Count the number of files in the Done/ folder.
    
    Returns:
        Number of completed task files
        
    This function counts all markdown files in the Done folder
    to determine total tasks completed.
    """
    if not DONE_FOLDER.exists():
        return 0
    
    return len(list(DONE_FOLDER.glob("*.md")))


def get_error_details(log_entries: list) -> list:
    """
    Extract detailed error information from log entries.
    
    Args:
        log_entries: List of log entry dictionaries
        
    Returns:
        List of error descriptions
        
    This function finds all failed actions and extracts
    error details for the briefing.
    """
    errors = []
    
    for entry in log_entries:
        result = entry.get("result", "").lower()
        
        if result in ["failed", "error", "cancelled"]:
            error_info = {
                "timestamp": entry.get("timestamp", "Unknown"),
                "action": entry.get("action", "Unknown"),
                "filename": entry.get("filename", "Unknown"),
                "result": entry.get("result", "Unknown")
            }
            errors.append(error_info)
    
    return errors


def read_business_goals() -> str:
    """
    Read business goals from Business_Goals.md if it exists.
    
    Returns:
        Content of Business_Goals.md or empty string
        
    This function reads the business goals file to help
    generate relevant suggestions for the briefing.
    """
    if BUSINESS_GOALS_FILE.exists():
        try:
            return BUSINESS_GOALS_FILE.read_text(encoding='utf-8')
        except Exception:
            pass
    return ""


def read_dashboard() -> dict:
    """
    Read current dashboard status.
    
    Returns:
        Dictionary with dashboard metrics
        
    This function parses the Dashboard.md file to extract
    current status and pending tasks information.
    """
    status = {
        "pending_tasks": 0,
        "pending_approvals": 0,
        "overall_status": "Unknown"
    }
    
    if DASHBOARD_FILE.exists():
        try:
            content = DASHBOARD_FILE.read_text(encoding='utf-8')
            
            # Parse frontmatter
            if content.startswith("---"):
                end_marker = content.find("---", 3)
                if end_marker > 3:
                    frontmatter = content[3:end_marker].strip()
                    
                    for line in frontmatter.split("\n"):
                        if ":" in line:
                            key, value = line.split(":", 1)
                            key = key.strip()
                            value = value.strip()
                            
                            if key == "pending_tasks":
                                status["pending_tasks"] = int(value) if value.isdigit() else 0
                            elif key == "pending_approvals":
                                status["pending_approvals"] = int(value) if value.isdigit() else 0
                            elif key == "status":
                                status["overall_status"] = value
        except Exception:
            pass
    
    return status


def generate_suggestions(log_counts: dict, dashboard_status: dict) -> list:
    """
    Generate proactive suggestions based on the data.
    
    Args:
        log_counts: Dictionary with action counts
        dashboard_status: Dictionary with dashboard metrics
        
    Returns:
        List of suggestion strings
        
    This function analyzes the week's activity and generates
    relevant suggestions for improvement.
    """
    suggestions = []
    
    # Suggestion based on email volume
    if log_counts["emails_processed"] > 50:
        suggestions.append("Consider setting up email filters for better organization")
    elif log_counts["emails_processed"] < 5:
        suggestions.append("Email monitoring is active but low volume this week")
    
    # Suggestion based on WhatsApp activity
    if log_counts["whatsapp_messages"] > 20:
        suggestions.append("High WhatsApp activity - consider dedicated response templates")
    
    # Suggestion based on social media
    total_social = (log_counts["facebook_posts"] + log_counts["instagram_posts"] + 
                   log_counts["twitter_posts"] + log_counts["linkedin_posts"])
    if total_social > 10:
        suggestions.append("Strong social media presence - maintain consistent posting schedule")
    elif total_social == 0:
        suggestions.append("Consider increasing social media engagement next week")
    
    # Suggestion based on errors
    if log_counts["errors"] > 0:
        suggestions.append(f"Review {log_counts['errors']} error(s) in logs and address root causes")
    
    # Suggestion based on pending items
    if dashboard_status["pending_tasks"] > 5:
        suggestions.append(f"Clear backlog of {dashboard_status['pending_tasks']} pending tasks")
    
    if dashboard_status["pending_approvals"] > 3:
        suggestions.append(f"Review {dashboard_status['pending_approvals']} pending approvals")
    
    # Default suggestions if none generated
    if not suggestions:
        suggestions = [
            "System running smoothly - continue current operations",
            "Review Company Handbook for optimization opportunities",
            "Consider setting up additional automation rules"
        ]
    
    return suggestions[:3]  # Return max 3 suggestions


def generate_executive_summary(log_counts: dict, total_done: int) -> str:
    """
    Generate a 2-3 sentence executive summary.
    
    Args:
        log_counts: Dictionary with action counts
        total_done: Total tasks completed
        
    Returns:
        Executive summary string
        
    This function creates a brief overview of the week's activity.
    """
    total_actions = sum([
        log_counts["emails_processed"],
        log_counts["whatsapp_messages"],
        log_counts["facebook_posts"],
        log_counts["instagram_posts"],
        log_counts["twitter_posts"],
        log_counts["linkedin_posts"],
        log_counts["files_processed"]
    ])
    
    if total_actions == 0:
        return "This was a quiet week with minimal automated activity. All monitoring systems remained operational."
    
    if total_actions < 20:
        return f"This week saw light activity with {total_actions} total actions processed. {total_done} tasks were completed successfully."
    
    if total_actions < 100:
        return f"A productive week with {total_actions} actions across all channels. {total_done} tasks completed, demonstrating consistent automation performance."
    
    return f"Highly active week with {total_actions} total actions processed. The AI Employee handled {total_done} completed tasks with strong efficiency across all monitored channels."


def generate_briefing():
    """
    Generate the weekly CEO briefing file.
    
    This function collects all data, analyzes it, and creates
    a comprehensive briefing document in the Briefings folder.
    """
    print("[BRIEFING] Generating weekly CEO briefing...")
    
    # Get date range
    monday, sunday = get_date_range()
    
    # Read logs for the week
    log_entries = read_logs_for_week(monday, sunday)
    
    # Count by type
    log_counts = count_logs_by_type(log_entries)
    
    # Count done files
    total_done = count_done_files()
    
    # Get error details
    errors = get_error_details(log_entries)
    
    # Read dashboard status
    dashboard_status = read_dashboard()
    
    # Generate suggestions
    suggestions = generate_suggestions(log_counts, dashboard_status)
    
    # Generate executive summary
    summary = generate_executive_summary(log_counts, total_done)
    
    # Calculate response rate
    total_comm = log_counts["emails_processed"] + log_counts["whatsapp_messages"]
    response_rate = "N/A" if total_comm == 0 else f"{round((total_done / max(total_comm, 1)) * 100, 1)}%"
    
    # Generate filename
    filename = f"BRIEFING_{datetime.now().strftime('%Y-%m-%d')}.md"
    filepath = BRIEFINGS_FOLDER / filename
    
    # Create briefing content
    content = f"""---
generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
period: {monday.strftime('%Y-%m-%d')} to {sunday.strftime('%Y-%m-%d')}
type: weekly_ceo_briefing
---

# 🏢 Monday Morning CEO Briefing
## Week of {monday.strftime('%B %d')} to {sunday.strftime('%B %d, %Y')}

## 📊 Executive Summary
{summary}

## 📧 Communications
- Emails Processed: {log_counts['emails_processed']}
- WhatsApp Messages: {log_counts['whatsapp_messages']}
- Response Rate: {response_rate}

## 📱 Social Media Activity
- Facebook Posts: {log_counts['facebook_posts']}
- Instagram Posts: {log_counts['instagram_posts']}
- Twitter Posts: {log_counts['twitter_posts']}
- LinkedIn Posts: {log_counts['linkedin_posts']}
- Total Reach: Track engagement metrics in each platform

## ✅ Tasks Completed
- Total Tasks Done: {total_done}
- Files Processed: {log_counts['files_processed']}
- Approvals Processed: {log_counts['approvals']}
- Rejections: {log_counts['rejections']}

## ⚠️ Issues & Errors
"""
    
    if errors:
        for error in errors[:10]:  # Show max 10 errors
            content += f"- [{error['timestamp']}] {error['action']}: {error['filename']} ({error['result']})\n"
    else:
        content += "- No errors reported this week ✅\n"
    
    content += f"""
## 💡 Proactive Suggestions
"""
    for i, suggestion in enumerate(suggestions, 1):
        content += f"- {suggestion}\n"
    
    content += f"""
## 🎯 Next Week Priorities
- Continue monitoring all channels
- Review any pending approvals
- Check subscription costs

---
*Generated automatically by AI Employee Gold Tier*
*Review time: ~2 minutes*
"""
    
    # Write the briefing file
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"[BRIEFING] ✅ Briefing saved: {filename}")
    print("[BRIEFING] Please review in Briefings/ folder")
    
    # Update dashboard with briefing link
    update_dashboard_with_briefing(filename)


def update_dashboard_with_briefing(briefing_filename: str):
    """
    Update Dashboard.md with a link to the latest briefing.
    
    Args:
        briefing_filename: Name of the generated briefing file
        
    This function adds a note about the latest briefing to
    the dashboard for easy access.
    """
    try:
        if DASHBOARD_FILE.exists():
            content = DASHBOARD_FILE.read_text(encoding='utf-8')
            
            # Add briefing info if not already present
            if "Latest Briefing" not in content:
                # Find a good place to add briefing info
                if "## Quick Stats" in content:
                    content = content.replace(
                        "## Quick Stats",
                        f"## 📋 Latest Briefing\n- [{briefing_filename}](Briefings/{briefing_filename})\n\n## Quick Stats"
                    )
                
                DASHBOARD_FILE.write_text(content, encoding='utf-8')
                print(f"[BRIEFING] Dashboard updated with briefing link")
    except Exception as e:
        print(f"[WARNING] Failed to update dashboard: {e}")


def run_check():
    """
    Run a single check to see if briefing should be generated.
    
    This function checks the current time and generates the
    briefing if it's Sunday between 9:00 PM and 10:00 PM.
    """
    if should_generate_briefing():
        generate_briefing()
    else:
        next_briefing = get_next_briefing_time()
        print(f"[BRIEFING] Next briefing: {next_briefing.strftime('%A %I:%M %p')}")


def main():
    """
    Main entry point for the CEO briefing generator.
    
    This function initializes the system and runs continuous
    checks every hour to determine if the weekly briefing
    should be generated.
    """
    print("=" * 50)
    print("AI Employee - CEO Briefing Generator")
    print("=" * 50)
    print(f"[INFO] Checking every {CHECK_INTERVAL // 60} minutes")
    print("[INFO] Briefing scheduled: Sunday 9:00 PM")
    print("[INFO] Press Ctrl+C to stop...")
    print("=" * 50)
    
    # Ensure folders exist
    ensure_folders_exist()
    
    try:
        # Run initial check
        run_check()
        
        # Continue checking every hour
        while True:
            time.sleep(CHECK_INTERVAL)
            run_check()
            
    except KeyboardInterrupt:
        # Handle graceful shutdown on Ctrl+C
        print("\n[INFO] Stopping briefing generator...")
    
    except Exception as e:
        # Handle any unexpected errors
        print(f"[ERROR] Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
