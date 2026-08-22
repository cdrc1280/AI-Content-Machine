"""
scheduler.py (v4 — 7-Day Weekly Schedule Matrix)
=================================================
Automated Content Machine Scheduler with independent configurations
for Monday through Sunday. 100% Zero-Dependency (Pure Python Standard Library).
"""

import os
import sys
import json
import time
import datetime
import logging
import threading
import config
from main import run_prompt_batch

CONFIG_FILE = os.path.join(getattr(config, "DATA_DIR", "data"), "weekly_schedule.json")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("content_machine.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

DEFAULT_WEEKLY_CONFIG = {
    "enabled": True,
    "days": {
        "monday": {
            "name": "Monday",
            "icon": "⚡",
            "enabled": True,
            "times": ["08:00 AM", "06:00 PM"]
        },
        "tuesday": {
            "name": "Tuesday",
            "icon": "📜",
            "enabled": True,
            "times": ["08:00 AM", "06:00 PM"]
        },
        "wednesday": {
            "name": "Wednesday",
            "icon": "🌊",
            "enabled": True,
            "times": ["08:00 AM", "06:00 PM"]
        },
        "thursday": {
            "name": "Thursday",
            "icon": "🧠",
            "enabled": True,
            "times": ["08:00 AM", "06:00 PM"]
        },
        "friday": {
            "name": "Friday",
            "icon": "🇵🇭",
            "enabled": True,
            "times": ["08:00 AM", "06:00 PM"]
        },
        "saturday": {
            "name": "Saturday",
            "icon": "🚀",
            "enabled": True,
            "times": ["10:00 AM", "07:00 PM"]
        },
        "sunday": {
            "name": "Sunday",
            "icon": "🏛️",
            "enabled": True,
            "times": ["10:00 AM", "07:00 PM"]
        }
    }
}


def parse_time_to_24h(t_str):
    """
    Parse a 12h AM/PM or 24h string into standard HH:MM (24h) format.
    Accepts: '8:00 AM', '08:00 AM', '6:00 PM', '06:00 PM', '8:00am', '6pm', '18:00'.
    """
    s = str(t_str).strip().upper()
    for fmt in ("%I:%M %p", "%I:%M%p", "%I %p", "%I%p", "%H:%M"):
        try:
            return datetime.datetime.strptime(s, fmt).strftime("%H:%M")
        except ValueError:
            pass
    return None


def format_24h_to_12h(hh_mm_str):
    """Format HH:MM into friendly 12-hour AM/PM string (e.g. '08:00 AM')."""
    try:
        return datetime.datetime.strptime(hh_mm_str.strip(), "%H:%M").strftime("%I:%M %p")
    except Exception:
        return str(hh_mm_str)


def load_weekly_config():
    """Load weekly schedule configuration from disk or create default."""
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, dict):
                    data = {}
                # Merge missing days if any
                merged_days = dict(DEFAULT_WEEKLY_CONFIG["days"])
                for d, cfg in data.get("days", {}).items():
                    if isinstance(cfg, dict):
                        merged_days[d] = cfg
                data["days"] = merged_days
                if "enabled" not in data:
                    data["enabled"] = True
                return data
        except Exception as e:
            logger.error(f"Error loading weekly schedule config: {e}")
    
    # Save default
    save_weekly_config(DEFAULT_WEEKLY_CONFIG)
    return DEFAULT_WEEKLY_CONFIG


def save_weekly_config(cfg):
    """Save weekly schedule configuration to disk."""
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        return True
    except Exception as e:
        logger.error(f"Error saving weekly schedule: {e}")
        return False


def run_day_job(day_key):
    """Execute scheduled generation for a specific day."""
    cfg = load_weekly_config()
    day_cfg = cfg.get("days", {}).get(day_key, {})
    if not day_cfg.get("enabled", True):
        logger.info(f"Scheduled job for {day_key.upper()} skipped (day disabled).")
        return

    logger.info(f"\n{'='*60}")
    logger.info(f"⏰ EXECUTING SCHEDULED JOB FOR {day_key.upper()}")
    logger.info(f"{'='*60}\n")

    try:
        results = run_prompt_batch(
            prompt=None,
            num_videos=1,
            duration=getattr(config, "VIDEO_DURATION_SECONDS", 60),
            dry_run=False
        )
        logger.info(f"✅ Finished scheduled job for {day_key.upper()}. Total generated: {len(results) if results else 0}")
    except Exception as e:
        logger.error(f"❌ {day_key.upper()} Job failed: {e}")
        import traceback
        logger.error(traceback.format_exc())


# ── ZERO-DEPENDENCY SCHEDULER ENGINE ─────────────────────────────────────────

_LAST_TRIGGERED_SLOT = None  # Tracks e.g. "2026-08-23_monday_08:00"


def _check_and_run_pending_jobs():
    """
    Pure Python scheduler checker: runs every 20s.
    Checks if today is enabled and current 12h/24h time matches any configured posting time.
    """
    global _LAST_TRIGGERED_SLOT
    cfg = load_weekly_config()
    if not cfg.get("enabled", True):
        return

    now = datetime.datetime.now()
    today_key = now.strftime("%A").lower()
    current_time_str = now.strftime("%H:%M")
    today_date_str = now.strftime("%Y-%m-%d")

    day_cfg = cfg.get("days", {}).get(today_key, {})
    if not day_cfg.get("enabled", True):
        return

    times = day_cfg.get("times", [])
    if isinstance(times, str):
        times = [t.strip() for t in times.split(",") if t.strip()]

    normalized_times = []
    for t in times:
        parsed_24 = parse_time_to_24h(t)
        if parsed_24:
            normalized_times.append(parsed_24)

    if current_time_str in normalized_times:
        slot_key = f"{today_date_str}_{today_key}_{current_time_str}"
        if _LAST_TRIGGERED_SLOT != slot_key:
            _LAST_TRIGGERED_SLOT = slot_key
            logger.info(f"⏰ [TRIGGER HIT] Scheduled time {format_24h_to_12h(current_time_str)} reached for {today_key.upper()}!")
            threading.Thread(target=run_day_job, args=(today_key,), daemon=True).start()


def setup_schedule_jobs():
    """Register and log all 7 active weekly time slots."""
    cfg = load_weekly_config()
    if not cfg.get("enabled", True):
        logger.info("Weekly scheduler master switch is OFF.")
        return 0

    total_jobs = 0
    for day_key, day_cfg in cfg.get("days", {}).items():
        if not day_cfg.get("enabled", True):
            continue

        times = day_cfg.get("times", [])
        if isinstance(times, str):
            times = [t.strip() for t in times.split(",") if t.strip()]

        for t in times:
            parsed_24 = parse_time_to_24h(t)
            if parsed_24:
                clean_time_12h = format_24h_to_12h(parsed_24)
                logger.info(f"  Registered {day_key.capitalize()} at {clean_time_12h}")
                total_jobs += 1
            else:
                logger.error(f"Invalid time '{t}' for {day_key}")

    return total_jobs


# ── BACKGROUND DAEMON THREAD ──────────────────────────────────────────────────

_DAEMON_THREAD = None
_DAEMON_RUNNING = False


def _daemon_worker():
    global _DAEMON_RUNNING
    logger.info("Background 7-Day Scheduler Daemon loop started (Pure-Python Zero-Dependency).")
    while _DAEMON_RUNNING:
        try:
            _check_and_run_pending_jobs()
        except Exception as e:
            logger.error(f"Error in scheduler loop: {e}")
        time.sleep(20)
    logger.info("Background 7-Day Scheduler Daemon loop stopped.")


def start_scheduler_daemon():
    """Start in-process scheduler daemon thread."""
    global _DAEMON_THREAD, _DAEMON_RUNNING
    if _DAEMON_RUNNING:
        return True

    setup_schedule_jobs()
    _DAEMON_RUNNING = True
    _DAEMON_THREAD = threading.Thread(target=_daemon_worker, daemon=True)
    _DAEMON_THREAD.start()
    return True


def stop_scheduler_daemon():
    """Stop in-process scheduler daemon thread."""
    global _DAEMON_RUNNING
    _DAEMON_RUNNING = False
    return True


def is_scheduler_daemon_running():
    """Return True if background scheduler is active."""
    return _DAEMON_RUNNING


def run_today_now():
    """Manually trigger today's scheduled video immediately."""
    day_name = datetime.datetime.now().strftime("%A").lower()
    t = threading.Thread(target=run_day_job, args=(day_name,), daemon=True)
    t.start()
    return day_name


def run_scheduler_cli():
    """CLI runner when running python scheduler.py directly."""
    logger.info("==================================================")
    logger.info("AI Content Machine — 7-Day Weekly Scheduler Engine")
    logger.info("==================================================")
    
    total = setup_schedule_jobs()
    logger.info(f"Total active weekly trigger slots: {total}")

    if "--now" in sys.argv or "--run-today" in sys.argv:
        day_name = datetime.datetime.now().strftime("%A").lower()
        logger.info(f"Running today's ({day_name.upper()}) schedule immediately...")
        run_day_job(day_name)

    logger.info("Scheduler active. Waiting for scheduled triggers. Press Ctrl+C to exit.\n")
    while True:
        try:
            _check_and_run_pending_jobs()
            time.sleep(20)
        except KeyboardInterrupt:
            logger.info("Scheduler stopped by user.")
            break


if __name__ == "__main__":
    run_scheduler_cli()
