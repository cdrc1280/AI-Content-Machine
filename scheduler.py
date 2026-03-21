"""
scheduler.py
============
Runs the AI Content Machine automatically on a schedule.
Once this is running, you don't need to do anything.

Default: Runs once every day at 9:00 AM.
You can change the schedule below.

HOW TO KEEP IT RUNNING:
  Option A (Local computer): Just keep this terminal open
  Option B (VPS/Server):     Use 'screen' or 'tmux' so it runs in background
  Option C (Free GitHub Actions): See SETUP.md for instructions

Run with:   python scheduler.py
"""

import schedule
import time
import datetime
import logging
import sys

from main import run_once

# ---- LOGGING SETUP ----
# This creates a log file so you can see what happened while you were sleeping
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("content_machine.log"),   # Save to file
        logging.StreamHandler(sys.stdout)             # Also print to screen
    ]
)
logger = logging.getLogger(__name__)


# ============================================================
# SCHEDULE CONFIGURATION
# Change these times to control when videos are posted
# ============================================================

# What time to post each day (24-hour format)
DAILY_POST_TIME = "09:00"     # 9:00 AM every day

# Optional: Post multiple times per day (comment out what you don't need)
# MORNING_POST_TIME = "08:00"
# EVENING_POST_TIME = "20:00"

# Optional: Post only on weekdays
# (change 'every().day' to 'every().monday' etc.)


def scheduled_job():
    """
    This function runs on the schedule.
    It calls the main pipeline and logs the result.
    """
    logger.info("=" * 50)
    logger.info("SCHEDULED JOB STARTED")
    logger.info("=" * 50)
    
    try:
        result = run_once(dry_run=False)
        
        if result and result.get("status") == "success":
            topic = result.get("topic", {}).get("video_title", "Unknown")
            duration = result.get("duration_seconds", 0)
            logger.info(f"SUCCESS: '{topic}' created in {duration}s")
        else:
            logger.error("Job failed or returned no result")
            
    except Exception as e:
        logger.error(f"Unhandled error in scheduled job: {e}")
        import traceback
        logger.error(traceback.format_exc())


def run_scheduler():
    """
    Set up and start the scheduler.
    This runs forever (until you stop it with Ctrl+C).
    """
    logger.info("AI Content Machine Scheduler Starting...")
    logger.info(f"Scheduled to run daily at: {DAILY_POST_TIME}")
    logger.info("Press Ctrl+C to stop\n")
    
    # Schedule the job
    schedule.every().day.at(DAILY_POST_TIME).do(scheduled_job)
    
    # Uncomment for twice-daily posting:
    # schedule.every().day.at(MORNING_POST_TIME).do(scheduled_job)
    # schedule.every().day.at(EVENING_POST_TIME).do(scheduled_job)
    
    # Show next scheduled run time
    next_run = schedule.next_run()
    logger.info(f"Next run scheduled for: {next_run}")
    
    # Run immediately if --now flag is passed
    if "--now" in sys.argv:
        logger.info("--now flag detected. Running immediately...")
        scheduled_job()
    
    # Main loop: check the schedule every minute
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every 60 seconds


# ============================================================
# GitHub Actions YAML (for FREE cloud scheduling)
# Save this as .github/workflows/daily_video.yml
# ============================================================
GITHUB_ACTIONS_YAML = """
# .github/workflows/daily_video.yml
# This runs your content machine for FREE on GitHub's servers
# every day at 9:00 AM UTC (adjust cron for your timezone)

name: Daily AI Video

on:
  schedule:
    - cron: '0 1 * * *'   # 1:00 AM UTC = 9:00 AM Philippines time
  workflow_dispatch:        # Also allows manual trigger from GitHub

jobs:
  create-video:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        sudo apt-get install -y ffmpeg
        pip install -r requirements.txt
    
    - name: Run content machine
      env:
        ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
        PEXELS_API_KEY: ${{ secrets.PEXELS_API_KEY }}
        FACEBOOK_PAGE_ACCESS_TOKEN: ${{ secrets.FACEBOOK_PAGE_ACCESS_TOKEN }}
        FACEBOOK_PAGE_ID: ${{ secrets.FACEBOOK_PAGE_ID }}
        TIKTOK_ACCESS_TOKEN: ${{ secrets.TIKTOK_ACCESS_TOKEN }}
        YOUTUBE_TOKEN_JSON: ${{ secrets.YOUTUBE_TOKEN_JSON }}
      run: python main.py
"""


if __name__ == "__main__":
    # Print the GitHub Actions YAML if requested
    if "--github-yaml" in sys.argv:
        print(GITHUB_ACTIONS_YAML)
        sys.exit(0)
    
    run_scheduler()
