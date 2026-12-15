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
QUEUE_FILE  = os.path.join(getattr(config, "DATA_DIR", "data"), "scheduled_queue.json")

# ── SCHEDULED DEPLOYMENT QUEUE MANAGER ───────────────────────────────────────

def load_scheduled_queue():
    """Load pre-generated or planned video queue for daily auto-deployment."""
    os.makedirs(os.path.dirname(QUEUE_FILE), exist_ok=True)
    if os.path.exists(QUEUE_FILE):
        try:
            with open(QUEUE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception as e:
            logger.error(f"Error loading scheduled queue: {e}")
    return []


def save_scheduled_queue(queue_list):
    """Save scheduled video queue to disk."""
    os.makedirs(os.path.dirname(QUEUE_FILE), exist_ok=True)
    try:
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(queue_list, f, indent=2)
        return True
    except Exception as e:
        logger.error(f"Error saving scheduled queue: {e}")
        return False


def add_to_scheduled_queue(items):
    """
    Enroll a batch of videos (e.g. 40-video pack) into the daily deployment queue.
    """
    queue = load_scheduled_queue()
    added_count = 0
    now_str = datetime.datetime.now().isoformat()

    if isinstance(items, dict):
        items = [items]

    for item in items:
        q_id = f"q_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}_{len(queue) + 1}"
        entry = {
            "id": q_id,
            "title": item.get("title") or item.get("script_title") or item.get("custom_prompt") or "Viral Video",
            "master_prompt": item.get("master_prompt") or item.get("prompt") or item.get("title", ""),
            "art_style": item.get("art_style") or item.get("art_style_id", "auto"),
            "status": "pending",  # pending | deployed | error
            "duration": item.get("duration", 60),
            "video_id": item.get("video_id"),
            "youtube_video": item.get("youtube_video"),
            "shorts_video": item.get("shorts_video"),
            "thumbnail": item.get("thumbnail"),
            "micro_concept": item.get("micro_concept"),
            "created_at": now_str,
            "deployed_at": None,
            "deployment_slot": f"Day {len(queue) + 1}"
        }
        queue.append(entry)
        added_count += 1

    save_scheduled_queue(queue)
    logger.info(f"[QUEUE] Enrolled {added_count} video(s) into Daily Scheduled Queue (Total in queue: {len(queue)})")
    return added_count


def get_scheduled_queue_stats():
    """Return summary statistics of the daily scheduled deployment queue."""
    queue = load_scheduled_queue()
    total = len(queue)
    pending = sum(1 for q in queue if q.get("status") == "pending")
    deployed = sum(1 for q in queue if q.get("status") == "deployed")
    return {
        "total_queued": total,
        "pending": pending,
        "deployed": deployed,
        "items": queue
    }


def clear_scheduled_queue():
    """Reset the scheduled deployment queue."""
    save_scheduled_queue([])
    logger.info("[QUEUE] Scheduled deployment queue cleared.")
    return True


def remove_from_scheduled_queue(queue_id):
    """Remove a specific item from the queue."""
    queue = load_scheduled_queue()
    new_q = [q for q in queue if q.get("id") != queue_id]
    save_scheduled_queue(new_q)
    return len(new_q) < len(queue)


def deploy_next_queued_video(dry_run=False):
    """
    Deploy the next pending video from the Scheduled Deployment Queue.
    If pre-rendered, auto-posts it; if planned micro-concept, renders & posts.
    """
    queue = load_scheduled_queue()
    next_item = next((q for q in queue if q.get("status") == "pending"), None)

    if not next_item:
        logger.info("[QUEUE] No pending videos in the daily queue.")
        return None

    logger.info(f"[QUEUE] 🚀 Deploying queued video: '{next_item.get('title')}' (ID: {next_item.get('id')})")
    
    try:
        # Check if already rendered
        yt_path = next_item.get("youtube_video")
        shorts_path = next_item.get("shorts_video")
        
        if yt_path and os.path.exists(yt_path):
            if dry_run:
                logger.info(f"[QUEUE DRY-RUN] Pre-rendered video '{next_item.get('title')}' deployed (Upload skipped).")
                next_item["status"] = "deployed"
                next_item["deployed_at"] = datetime.datetime.now().isoformat()
                next_item["uploads"] = {"mode": "dry_run"}
            else:
                from uploader import upload_everywhere_v2
                script = {"title": next_item.get("title")}
                uploads = upload_everywhere_v2(
                    youtube_video=yt_path,
                    tiktok_video=shorts_path,
                    script=script,
                    thumbnail_path=next_item.get("thumbnail"),
                    shorts_video=shorts_path
                )
                next_item["status"] = "deployed"
                next_item["deployed_at"] = datetime.datetime.now().isoformat()
                next_item["uploads"] = uploads
                logger.info(f"[QUEUE] ✅ Successfully auto-posted '{next_item.get('title')}' across platforms!")
        else:
            # Render on-demand from micro concept or prompt
            from main import run_prompt_batch
            m_concept = next_item.get("micro_concept")
            custom_p = next_item.get("title") if not m_concept else None
            results = run_prompt_batch(
                prompt=custom_p,
                num_videos=1,
                duration_seconds=next_item.get("duration", 60),
                dry_run=dry_run,
                art_style=next_item.get("art_style")
            )
            if results and results[0].get("status") == "success":
                res = results[0]
                next_item["status"] = "deployed"
                next_item["deployed_at"] = datetime.datetime.now().isoformat()
                next_item["youtube_video"] = res.get("youtube_video")
                next_item["shorts_video"] = res.get("shorts_video")
                next_item["thumbnail"] = res.get("thumbnail")
                next_item["uploads"] = res.get("uploads")
                logger.info(f"[QUEUE] ✅ Rendered & deployed on schedule: '{next_item.get('title')}'!")
            else:
                next_item["status"] = "error"
                next_item["error"] = "Rendering failed during scheduled deployment"

        save_scheduled_queue(queue)
        return next_item
    except Exception as e:
        logger.error(f"[QUEUE ERROR] Failed to deploy queued video {next_item.get('id')}: {e}")
        next_item["status"] = "error"
        next_item["error"] = str(e)
        save_scheduled_queue(queue)
        return next_item


# ── SCHEDULED TRIGGER RUNNER ─────────────────────────────────────────────────

def run_day_job(day_key):
    """Execute scheduled generation or queue deployment for a specific day."""
    cfg = load_weekly_config()
    day_cfg = cfg.get("days", {}).get(day_key, {})
    if not day_cfg.get("enabled", True):
        logger.info(f"Scheduled job for {day_key.upper()} skipped (day disabled).")
        return

    logger.info(f"\n{'='*60}")
    logger.info(f"⏰ EXECUTING DAILY SCHEDULED JOB FOR {day_key.upper()}")
    logger.info(f"{'='*60}\n")

    try:
        # Check if there are pending videos in the 40-video daily deployment queue
        queue = load_scheduled_queue()
        pending_item = next((q for q in queue if q.get("status") == "pending"), None)

        if pending_item:
            logger.info(f"📦 Found pending video in Daily Campaign Queue: '{pending_item.get('title')}'. Deploying...")
            res = deploy_next_queued_video(dry_run=False)
            logger.info(f"✅ Daily Queue Deployment complete for {day_key.upper()}: {res.get('status') if res else 'None'}")
        else:
            logger.info("ℹ️ Daily Campaign Queue empty. Generating fresh viral video for the day...")
            results = run_prompt_batch(
                prompt=None,
                num_videos=1,
                duration_seconds=getattr(config, "VIDEO_DURATION_SECONDS", 60),
                dry_run=False
            )
            logger.info(f"✅ Finished scheduled job for {day_key.upper()}. Total generated: {len(results) if results else 0}")
    except Exception as e:
        logger.error(f"❌ {day_key.upper()} Job failed: {e}")
        import traceback
        logger.error(traceback.format_exc())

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
