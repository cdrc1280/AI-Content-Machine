"""
scheduler.py  (v2)
Runs the content machine automatically on a schedule.
Supports multiple videos per run, multiple runs per day.

Run continuously:    python scheduler.py
Run once now:        python scheduler.py --now
Run 3 videos now:    python scheduler.py --now --count=3
"""

import schedule, time, datetime, logging, sys
from main import run_batch

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("content_machine.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ── SCHEDULE CONFIG ──────────────────────────────────────────
# How many different videos to make each run
VIDEOS_PER_RUN = 2          # change to 3, 5, 10 etc.

# When to run each day (24h format, Philippines time)
SCHEDULE = [
    "08:00",   # morning batch
    "18:00",   # evening batch
]
# ─────────────────────────────────────────────────────────────


def scheduled_job(count=VIDEOS_PER_RUN):
    logger.info(f"SCHEDULED JOB STARTED — {count} video(s)")
    try:
        results = run_batch(num_videos=count, dry_run=False)
        if results:
            success = sum(1 for r in results if r.get("status") == "success")
            logger.info(f"JOB COMPLETE: {success}/{count} succeeded")
        else:
            logger.error("Job returned no results")
    except Exception as e:
        logger.error(f"Job failed: {e}")
        import traceback
        logger.error(traceback.format_exc())


def run_scheduler():
    logger.info("AI Content Machine Scheduler v2 starting...")
    logger.info(f"Videos per run: {VIDEOS_PER_RUN}")
    logger.info(f"Scheduled times: {SCHEDULE}")

    for t in SCHEDULE:
        schedule.every().day.at(t).do(scheduled_job)
        logger.info(f"  Scheduled at {t} every day")

    # Count total videos per day
    total_per_day = len(SCHEDULE) * VIDEOS_PER_RUN
    logger.info(f"Total videos per day: {total_per_day} ({len(SCHEDULE)} runs x {VIDEOS_PER_RUN})")

    # Run immediately if --now flag
    if "--now" in sys.argv:
        count = VIDEOS_PER_RUN
        for arg in sys.argv:
            if arg.startswith("--count="):
                try:
                    count = int(arg.split("=")[1])
                except ValueError:
                    pass
        logger.info(f"--now flag: running {count} video(s) immediately...")
        scheduled_job(count=count)

    logger.info("Waiting for scheduled times. Press Ctrl+C to stop.\n")

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    run_scheduler()
