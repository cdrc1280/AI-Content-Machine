"""
dashboard.py
============
Multi-Layer Secure Dashboard & Studio for AI Content Machine.
Features:
  - Dedicated Sign-In Portal (Public registration closed; only accessible to administrator).
  - Admin User & Team Management inside dashboard ("🛡️ Security" tab).
  - Zero-Plaintext Encrypted Key Vault (AES-128/256 PBKDF2 in SQLite).
  - Custom Prompt/Niche Studio with 30s/60s/90s duration and batch controls.
  - Cyberpunk Confirmation Modal & Neon Toast Notifications.
  - Real-time video generation streaming console logs & Token Efficiency Analytics.
  - Security Audit Logging & Session Management.

Run: python dashboard.py
Access at: http://localhost:8765
"""

import os
import sys
import json
import glob
import time
import datetime
import threading
import http.server
import urllib.parse
import webbrowser

import config
from storage_cleaner import get_storage_stats, cleanup_all_scratch_and_videos
from auth_engine import (
    authenticate_user, validate_session, terminate_session,
    change_user_password, get_security_audit_logs, count_users,
    list_all_users, create_user_by_admin, delete_user_by_admin,
    log_security_event
)
from vault_manager import (
    save_user_vault, get_user_vault, apply_vault_to_runtime,
    load_initial_admin_vault_to_runtime
)

PORT = getattr(config, "DASHBOARD_PORT", 8765)

# Load existing admin vault into memory if available
load_initial_admin_vault_to_runtime()

# In-memory execution state
DEFAULT_STAGES = [
    {"id": 1, "name": "Script Writing", "engine": "Google Flow", "icon": "⚡", "status": "pending"},
    {"id": 2, "name": "Voiceover", "engine": "Edge-TTS", "icon": "🎙️", "status": "pending"},
    {"id": 3, "name": "Stock Footage", "engine": "Pexels HD", "icon": "📥", "status": "pending"},
    {"id": 4, "name": "Assembly & Captions", "engine": "Subtitles + Ducking", "icon": "🎨", "status": "pending"},
    {"id": 5, "name": "Anti-AI Scrub", "engine": "Sanitizer", "icon": "🛡️", "status": "pending"},
    {"id": 6, "name": "Distribution", "engine": "YouTube & FB", "icon": "🚀", "status": "pending"}
]

GENERATION_STATE = {
    "is_running": False,
    "mode": "idle",
    "is_dry_run": False,
    "current_step": 0,
    "total_steps": 6,
    "step_title": "Pipeline Idle",
    "step_desc": "Waiting for generation trigger... Enter a prompt and click Generate!",
    "progress_percent": 0,
    "start_time": None,
    "elapsed_seconds": 0,
    "stages": [dict(s) for s in DEFAULT_STAGES],
    "logs": [],
    "last_result": None
}

SCHEDULER_STATE = {
    "is_running": False,
    "thread": None,
    "daily_quota": 2,
    "times": ["08:00", "18:00"]
}


def _update_stage_status(stage_num, status):
    """Update status of a specific stage (1-6)."""
    for s in GENERATION_STATE["stages"]:
        if s["id"] == stage_num:
            s["status"] = status
        elif s["id"] < stage_num:
            s["status"] = "completed"


def add_log(message):
    """Add a timestamped log and automatically advance the visual progress tracker."""
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    entry = f"[{timestamp}] {message}"
    GENERATION_STATE["logs"].append(entry)
    if len(GENERATION_STATE["logs"]) > 200:
        GENERATION_STATE["logs"].pop(0)

    # Automatic stage detection from engine output
    m = message.lower()
    if "step 1/6" in m or "generating viral script" in m:
        GENERATION_STATE["current_step"] = 1
        GENERATION_STATE["step_title"] = "Step 1/6: Generating Viral Script"
        GENERATION_STATE["step_desc"] = "Writing 60s hook, multi-scene storyboard & viral SEO prompts with Google Flow..."
        GENERATION_STATE["progress_percent"] = 15
        _update_stage_status(1, "active")

    elif "step 2/6" in m or "synthesizing voiceover" in m:
        GENERATION_STATE["current_step"] = 2
        GENERATION_STATE["step_title"] = "Step 2/6: Synthesizing Neural Voiceover"
        GENERATION_STATE["step_desc"] = "Synthesizing studio-grade narration with word-by-word timestamp alignment..."
        GENERATION_STATE["progress_percent"] = 35
        _update_stage_status(2, "active")

    elif "step 3/6" in m or "fetching visual stock" in m:
        GENERATION_STATE["current_step"] = 3
        GENERATION_STATE["step_title"] = "Step 3/6: Fetching HD Stock Footage"
        GENERATION_STATE["step_desc"] = "Downloading 1080p footage matching scene keywords via Pexels API..."
        GENERATION_STATE["progress_percent"] = 55
        _update_stage_status(3, "active")

    elif "step 4" in m or "assembling landscape" in m or "assembling vertical" in m or "generating high-ctr thumbnail" in m:
        GENERATION_STATE["current_step"] = 4
        GENERATION_STATE["step_title"] = "Step 4/6: Assembling Video & Captions"
        GENERATION_STATE["step_desc"] = "Rendering Ken Burns motion, ducked background audio, and animated subtitles..."
        GENERATION_STATE["progress_percent"] = 75
        _update_stage_status(4, "active")

    elif "sanitiz" in m or "anti-ai" in m:
        GENERATION_STATE["current_step"] = 5
        GENERATION_STATE["step_title"] = "Step 5/6: Anti-AI Metadata Scrubbing"
        GENERATION_STATE["step_desc"] = "Stripping synthetic FFmpeg markers and applying analog container fingerprints..."
        GENERATION_STATE["progress_percent"] = 88
        _update_stage_status(5, "active")

    elif "step 5/6" in m or "auto-posting" in m or "[dry run]" in m:
        GENERATION_STATE["current_step"] = 6
        is_dry = GENERATION_STATE.get("is_dry_run") or "dry run" in m
        if is_dry:
            GENERATION_STATE["step_title"] = "Step 6/6: Finalizing Test Run (No Uploads)"
            GENERATION_STATE["step_desc"] = "Verifying local render, audio tracks, and output files..."
        else:
            GENERATION_STATE["step_title"] = "Step 6/6: Auto-Posting to Platforms"
            GENERATION_STATE["step_desc"] = "Distributing video to YouTube (Main+Shorts) & Facebook (Page+Reels)..."
        GENERATION_STATE["progress_percent"] = 94
        _update_stage_status(6, "active")

    elif "finished successfully" in m or "all videos in batch finished" in m:
        GENERATION_STATE["current_step"] = 6
        GENERATION_STATE["step_title"] = "Generation Batch Complete! 🎉"
        GENERATION_STATE["step_desc"] = "All videos rendered, verified, and distributed successfully."
        GENERATION_STATE["progress_percent"] = 100
        for s in GENERATION_STATE["stages"]:
            s["status"] = "completed"


def load_all_reports():
    """Load run reports from output directory."""
    reports = []
    pattern = os.path.join(config.OUTPUT_DIR, "run_report_*.json")
    for path in sorted(glob.glob(pattern), reverse=True):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        item["_report_file"] = os.path.basename(path)
                        reports.append(item)
                elif isinstance(data, dict):
                    data["_report_file"] = os.path.basename(path)
                    reports.append(data)
        except Exception:
            continue
    return reports


def calculate_analytics():
    """Calculate aggregated KPI metrics."""
    reports = load_all_reports()
    total_videos = len(reports)
    yt_main = 0
    yt_shorts = 0
    fb_total = 0
    tt_total = 0
    success_count = 0
    genres = {}
    styles = {}

    for r in reports:
        status = r.get("status", "unknown")
        if status == "success":
            success_count += 1

        uploads = r.get("uploads") or {}
        if uploads.get("youtube_main") or uploads.get("youtube"):
            yt_main += 1
        if uploads.get("youtube_shorts"):
            yt_shorts += 1
        if uploads.get("facebook") or uploads.get("facebook_reel"):
            fb_total += 1
        if uploads.get("tiktok"):
            tt_total += 1

        idea = r.get("idea") or {}
        g_name = idea.get("genre_name") or r.get("script_title") or "General"
        genres[g_name] = genres.get(g_name, 0) + 1

        s_name = r.get("art_style") or "Default"
        styles[s_name] = styles.get(s_name, 0) + 1

    success_rate = round((success_count / total_videos * 100), 1) if total_videos > 0 else 100.0
    storage = get_storage_stats()

    from google_flow_engine import get_token_usage_stats
    tokens = get_token_usage_stats()

    return {
        "total_videos": total_videos,
        "success_rate": success_rate,
        "youtube_main": yt_main,
        "youtube_shorts": yt_shorts,
        "facebook_total": fb_total,
        "tiktok_total": tt_total,
        "genres": genres,
        "styles": styles,
        "storage": storage,
        "tokens": tokens,
        "recent_reports": reports[:25]
    }


def cancel_generation():
    """Abort currently running generation batch."""
    if GENERATION_STATE["is_running"]:
        GENERATION_STATE["cancel_requested"] = True
        GENERATION_STATE["is_running"] = False
        GENERATION_STATE["step_title"] = "Generation Cancelled"
        GENERATION_STATE["step_desc"] = "Pipeline stopped by user."
        GENERATION_STATE["remaining_seconds"] = 0
        add_log("[CANCEL] Video generation batch was aborted by user.")
        return True
    return False


def start_generation_thread(prompt, num_videos, duration, dry_run, art_style_id="auto", auto_queue=False):
    """Background worker for video generation."""
    if GENERATION_STATE["is_running"]:
        return False

    GENERATION_STATE["is_running"] = True
    GENERATION_STATE["cancel_requested"] = False
    GENERATION_STATE["is_dry_run"] = bool(dry_run)
    GENERATION_STATE["mode"] = "dry_run" if dry_run else "live_post"
    GENERATION_STATE["current_step"] = 0
    dur = duration or 60
    per_video_sec = 30 if dur <= 30 else (50 if dur <= 60 else 70)
    GENERATION_STATE["step_title"] = "Initializing Pipeline..."
    GENERATION_STATE["step_desc"] = "Preparing engine, validating keys & allocating batch workers..."
    GENERATION_STATE["progress_percent"] = 5
    GENERATION_STATE["start_time"] = time.time()
    GENERATION_STATE["elapsed_seconds"] = 0
    GENERATION_STATE["estimated_total_seconds"] = max(20, num_videos * per_video_sec)
    GENERATION_STATE["remaining_seconds"] = GENERATION_STATE["estimated_total_seconds"]
    GENERATION_STATE["stages"] = [dict(s) for s in DEFAULT_STAGES]
    GENERATION_STATE["logs"] = []
    GENERATION_STATE["last_result"] = None

    def worker():
        try:
            add_log(f"Starting batch of {num_videos} video(s) | Duration: {duration}s | Style: {art_style_id} | Dry-Run: {dry_run} | Daily Auto-Queue: {auto_queue}")
            if prompt:
                add_log(f"Custom master prompt: '{prompt}'")
            else:
                add_log("No prompt specified — auto-selecting viral trending topic")

            custom_style = None
            if art_style_id and art_style_id != "auto":
                try:
                    from art_style_manager import ART_STYLES
                    custom_style = next((s for s in ART_STYLES if s["id"] == art_style_id), None)
                except Exception:
                    pass

            from main import run_prompt_batch
            results = run_prompt_batch(
                prompt=prompt if prompt else None,
                num_videos=num_videos,
                duration_seconds=duration,
                art_style=custom_style,
                dry_run=dry_run,
                log_callback=add_log,
                auto_queue=auto_queue,
                cancel_check=lambda: GENERATION_STATE.get("cancel_requested", False)
            )
            GENERATION_STATE["last_result"] = results
            if GENERATION_STATE.get("cancel_requested"):
                add_log("[CANCEL] Generation stopped upon request.")
            else:
                add_log("All videos in batch finished successfully!")
        except Exception as e:
            add_log(f"FATAL ERROR in generation pipeline: {e}")
            import traceback
            add_log(traceback.format_exc()[:300])
        finally:
            GENERATION_STATE["is_running"] = False
            if GENERATION_STATE.get("start_time"):
                GENERATION_STATE["elapsed_seconds"] = int(time.time() - GENERATION_STATE["start_time"])
            GENERATION_STATE["remaining_seconds"] = 0

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return True


# ── DASHBOARD HTML WITH AUTH & VAULT ─────────────────────────────────────────

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Content Machine — Studio & Vault</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🤖</text></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<script>
  // Instant pre-render session check (strictly prevents login flicker on reload)
  (function() {
    try {
      var t = localStorage.getItem('ai_machine_token');
      if (!t && document.cookie) {
        var m = document.cookie.match(/(?:^|; )session_token=([^;]*)/);
        if (m) t = decodeURIComponent(m[1]);
      }
      if (t) {
        document.documentElement.classList.add('has-stored-session');
      } else {
        document.documentElement.classList.add('no-session');
      }
    } catch(e) {}
  })();
</script>
<style>
:root {
  --bg-dark: #06070b;
  --bg-surface: #0b0d14;
  --bg-card: #0e111a;
  --bg-card-hover: #131724;
  --bg-elevated: #161a29;
  --bg-input: #080a10;
  --border: #1b1f2e;
  --border-subtle: rgba(255, 255, 255, 0.06);
  --border-medium: rgba(255, 255, 255, 0.10);
  --border-strong: rgba(255, 255, 255, 0.18);
  --border-focus: #0284c7;
  
  --text-main: #f8fafc;
  --text-primary: #f8fafc;
  --text-secondary: #94a3b8;
  --text-muted: #64748b;
  
  --accent-red: #f43f5e;
  --accent-cyan: #38bdf8;
  --accent-green: #10b981;
  --accent-purple: #a855f7;
  --accent-amber: #f59e0b;
  
  --brand-primary: #0284c7;
  --brand-gradient: linear-gradient(135deg, #0ea5e9 0%, #2563eb 100%);
  --brand-glow: rgba(14, 165, 233, 0.22);
  
  --radius-xs: 4px;
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;
  --radius-xl: 20px;
  --radius-full: 9999px;
  
  --transition-fast: 0.15s cubic-bezier(0.16, 1, 0.3, 1);
  --transition-smooth: 0.22s cubic-bezier(0.16, 1, 0.3, 1);
}

.svg-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  vertical-align: middle;
  flex-shrink: 0;
  width: 1em;
  height: 1em;
  stroke-width: 2;
}

::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: #1f2538; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #2f3752; }

* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background-color: var(--bg-dark);
  color: var(--text-main);
  font-family: 'Plus Jakarta Sans', sans-serif;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* Zero-Flicker View Transitions */
#auth-view { display: none; }
#main-dashboard-view { display: none; }
html.has-stored-session #main-dashboard-view { display: block; }
html.has-stored-session #auth-view { display: none !important; }
html.no-session #auth-view { display: flex; }
html.no-session #main-dashboard-view { display: none !important; }

/* Dedicated Login View */
.auth-wrapper {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: radial-gradient(circle at 50% 30%, #151829 0%, #07080d 70%);
}
.auth-card {
  background: linear-gradient(145deg, #121422 0%, #0a0b12 100%);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 20px;
  padding: 40px 36px;
  width: 100%;
  max-width: 420px;
  box-shadow: 0 25px 60px -15px rgba(0,0,0,0.85), 0 0 45px -10px rgba(56, 189, 248, 0.25);
  position: relative;
  overflow: hidden;
}
.auth-card::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, #ff3366, #38bdf8, #00f090);
}
.auth-header { text-align: center; margin-bottom: 28px; }
.auth-logo { font-size: 44px; margin-bottom: 8px; }
.auth-title { font-size: 22px; font-weight: 800; color: #fff; letter-spacing: -0.5px; }
.auth-sub { font-size: 13px; color: var(--text-muted); margin-top: 4px; }

/* Top Navbar */
header {
  background: rgba(15, 17, 26, 0.85);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border);
  padding: 14px 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  position: sticky;
  top: 0;
  z-index: 100;
}
.brand { display: flex; align-items: center; gap: 12px; }
.logo-icon {
  width: 36px; height: 36px; border-radius: 10px;
  background: linear-gradient(135deg, var(--accent-red), var(--accent-purple));
  display: flex; align-items: center; justify-content: center;
  font-size: 18px; font-weight: 800; color: #fff;
}
.brand-title { font-weight: 800; font-size: 16px; letter-spacing: -0.3px; color: #fff; }
.brand-sub { font-size: 11px; color: var(--accent-cyan); font-weight: 600; }

.nav-tabs { display: flex; gap: 6px; }
.tab-btn {
  background: transparent; color: var(--text-muted); border: none;
  padding: 8px 14px; border-radius: 8px; font-size: 13px; font-weight: 600;
  cursor: pointer; transition: all 0.2s;
}
.tab-btn:hover { color: #fff; background: rgba(255,255,255,0.04); }
.tab-btn.active { color: #fff; background: var(--border); }

.user-profile-pill {
  display: flex; align-items: center; gap: 10px;
  background: #11131e; border: 1px solid var(--border);
  border-radius: 20px; padding: 4px 12px; font-size: 12px; font-weight: 700;
}
.btn-logout {
  background: transparent; border: none; color: var(--text-muted);
  cursor: pointer; font-size: 12px; font-weight: 600; padding: 4px 6px;
  border-radius: 6px; transition: color 0.2s;
}
.btn-logout:hover { color: var(--accent-red); }

/* Layout & Cards */
.container { max-width: 1280px; margin: 0 auto; padding: 28px 24px; flex: 1; width: 100%; }
.tab-content { display: none; }
.tab-content.active { display: block; animation: fadeIn 0.25s ease-out; }

@keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

.grid-2 { display: grid; grid-template-columns: 1.2fr 1fr; gap: 24px; }
.card {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 16px; padding: 24px; margin-bottom: 24px;
}
.card-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px; }
.card-title { font-weight: 800; font-size: 16px; color: #fff; display: flex; align-items: center; gap: 8px; }

/* Forms & Inputs */
.form-group { margin-bottom: 16px; }
.form-group label { display: block; font-size: 12px; font-weight: 700; margin-bottom: 6px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; }
.text-input, .select-input, .prompt-area {
  width: 100%; background: #090a10; border: 1px solid var(--border);
  border-radius: 10px; padding: 12px 14px; color: #fff;
  font-family: inherit; font-size: 14px; transition: border-color 0.2s;
}
.text-input:focus, .select-input:focus, .prompt-area:focus { outline: none; border-color: var(--border-focus); }
.prompt-area { min-height: 100px; resize: vertical; line-height: 1.5; }

/* Quick Chips */
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 18px; }
.chip {
  background: #121522; border: 1px solid #1f253a;
  border-radius: 20px; padding: 5px 12px; font-size: 11px; font-weight: 600;
  color: #a5b0c7; cursor: pointer; transition: all 0.2s;
}
.chip:hover { background: #1c2236; color: #fff; border-color: var(--accent-cyan); }

.controls-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; margin-bottom: 18px; }

/* Buttons */
.btn-primary {
  background: linear-gradient(135deg, #ff3366, #e6004c); color: #fff;
  border: none; border-radius: 10px; padding: 14px 24px; font-size: 14px;
  font-weight: 700; cursor: pointer; width: 100%; display: flex;
  align-items: center; justify-content: center; gap: 8px; transition: all 0.2s;
}
.btn-primary:hover { opacity: 0.92; box-shadow: 0 4px 20px rgba(255, 51, 102, 0.4); transform: translateY(-1px); }
.btn-secondary {
  background: #181a28; color: var(--text-main); border: 1px solid var(--border);
  border-radius: 10px; padding: 12px 20px; font-size: 13px; font-weight: 600;
  cursor: pointer; width: 100%; margin-top: 10px; transition: all 0.2s;
}
.btn-secondary:hover { background: #202336; }

/* Disabled Controls & Buttons */
.btn-primary:disabled, .btn-primary.btn-disabled,
.btn-secondary:disabled, .btn-secondary.btn-disabled {
  opacity: 0.38 !important;
  cursor: not-allowed !important;
  transform: none !important;
  box-shadow: none !important;
  filter: grayscale(0.5);
  pointer-events: none !important;
}
.text-input:disabled, .select-input:disabled, .prompt-area:disabled {
  opacity: 0.45 !important;
  cursor: not-allowed !important;
  background: #0d0f19 !important;
  border-color: #1a1e2f !important;
  color: #64748b !important;
}
.chip:disabled, .chip.chip-disabled {
  opacity: 0.35 !important;
  cursor: not-allowed !important;
  pointer-events: none !important;
  border-color: #1a1e2f !important;
  color: #64748b !important;
}

/* Searchable Art Style Dropdown */
.searchable-select-trigger {
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 14px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  user-select: none;
  transition: all 0.2s;
  min-height: 42px;
}
.searchable-select-trigger:hover {
  border-color: rgba(56, 189, 248, 0.4);
}
.searchable-select-trigger:focus,
.searchable-select-trigger.active {
  border-color: var(--accent-cyan);
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.2);
}
.searchable-select-trigger.disabled {
  opacity: 0.45 !important;
  cursor: not-allowed !important;
  pointer-events: none !important;
  background: #0d0f19 !important;
  border-color: #1a1e2f !important;
}

.searchable-select-popup {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  z-index: 1050;
  margin-top: 6px;
  background: #0d0f1a;
  border: 1px solid #232840;
  border-radius: 12px;
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.85), 0 0 20px rgba(56, 189, 248, 0.15);
  display: none;
  overflow: hidden;
  animation: dropdownIn 0.18s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}
.searchable-select-popup.open {
  display: block;
}
@keyframes dropdownIn {
  from { opacity: 0; transform: translateY(-6px) scale(0.98); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

.searchable-options-list {
  max-height: 260px;
  overflow-y: auto;
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.style-option-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s;
  background: transparent;
  border: 1px solid transparent;
}
.style-option-item:hover,
.style-option-item.highlighted {
  background: #141727;
  border-color: #272d47;
}
.style-option-item.selected {
  background: rgba(56, 189, 248, 0.12);
  border-color: rgba(56, 189, 248, 0.35);
}
.style-option-item.selected .style-opt-title {
  color: var(--accent-cyan);
}
.style-opt-icon { font-size: 16px; margin-top: 1px; flex-shrink: 0; }
.style-opt-info { flex: 1; min-width: 0; }
.style-opt-header { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.style-opt-title { font-weight: 700; font-size: 12px; color: #fff; }
.style-opt-badge {
  font-size: 9px; font-weight: 700; padding: 2px 6px; border-radius: 4px;
  background: #191c2e; color: #94a3b8; border: 1px solid #282f4c;
}
.style-opt-desc {
  font-size: 10px; color: var(--text-muted); margin-top: 2px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}

/* Stats Grid */
.stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }
.stat-box {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 12px; padding: 18px; position: relative; overflow: hidden;
}
.stat-box::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, var(--accent-red), var(--accent-cyan));
}
.stat-val { font-size: 30px; font-weight: 800; color: #fff; line-height: 1.1; margin-bottom: 4px; }
.stat-lbl { font-size: 11px; font-weight: 600; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; }

/* Console / Log Window */
.console-box {
  background: #08090d; border: 1px solid var(--border); border-radius: 10px;
  padding: 14px; height: 260px; overflow-y: auto; font-family: 'JetBrains Mono', monospace;
  font-size: 12px; line-height: 1.6; color: #b4bccf;
}
.console-box .log-entry { margin-bottom: 4px; border-bottom: 1px solid #11131c; padding-bottom: 2px; }

.refresh-icon {
  display: inline-block;
  transition: transform 0.2s ease-in-out;
}
.spinning {
  display: inline-block;
  animation: spin 0.6s linear infinite !important;
}
@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* Table / Video History */
.video-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.video-table th { text-align: left; padding: 12px 14px; color: var(--text-muted); border-bottom: 1px solid var(--border); font-size: 11px; text-transform: uppercase; }
.video-table td { padding: 12px 14px; border-bottom: 1px solid #171926; vertical-align: middle; }
.badge { display: inline-block; font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 4px; text-decoration: none; }
.badge-yt { background: #3d1414; color: #ff5555; border: 1px solid #751a1a; }
.badge-fb { background: #132442; color: #5b92e5; border: 1px solid #1c3c73; }
.badge-tt { background: #16171f; color: #00f2fe; border: 1px solid #283747; }
.badge-dry { background: #262112; color: #e5b95b; border: 1px solid #54441c; }
.badge-queue { background: rgba(0, 212, 255, 0.12); color: var(--accent-cyan); border: 1px solid rgba(0, 212, 255, 0.3); }
.status-pill { padding: 3px 8px; border-radius: 20px; font-size: 10px; font-weight: 700; }
.status-success { background: rgba(0,240,144,0.12); color: var(--accent-green); }
.status-failed { background: rgba(255,51,102,0.12); color: var(--accent-red); }
.status-pending { background: rgba(0,212,255,0.12); color: var(--accent-cyan); }

/* Quick Count Selector Pills */
.count-pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 6px;
}
.count-pill-btn {
  background: #111422;
  border: 1px solid #22273c;
  color: #94a3b8;
  font-size: 11px;
  font-weight: 700;
  padding: 5px 10px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.count-pill-btn:hover {
  background: #191e32;
  color: #fff;
  border-color: #3b4468;
}
.count-pill-btn.active {
  background: rgba(0, 212, 255, 0.16);
  border-color: var(--accent-cyan);
  color: var(--accent-cyan);
  box-shadow: 0 0 8px rgba(0, 212, 255, 0.25);
}

/* Diagnostic Box */
.diag-card { background: #0c0d14; border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 12px; display: flex; align-items: center; justify-content: space-between; }
.diag-title { font-weight: 700; font-size: 14px; }
.diag-status { font-size: 12px; font-weight: 600; }

/* Pipeline Progress Monitor & Beacons */
.beacon-idle {
  width: 12px; height: 12px; border-radius: 50%;
  background: #3a415a; display: inline-block;
}
.beacon-active {
  width: 12px; height: 12px; border-radius: 50%;
  background: var(--accent-cyan); display: inline-block;
  box-shadow: 0 0 14px var(--accent-cyan);
  animation: pulseBeacon 1.2s infinite ease-in-out;
}
.beacon-complete {
  width: 12px; height: 12px; border-radius: 50%;
  background: var(--accent-green); display: inline-block;
  box-shadow: 0 0 10px var(--accent-green);
}
@keyframes pulseBeacon {
  0% { transform: scale(0.9); opacity: 0.7; box-shadow: 0 0 4px var(--accent-cyan); }
  50% { transform: scale(1.3); opacity: 1; box-shadow: 0 0 16px var(--accent-cyan); }
  100% { transform: scale(0.9); opacity: 0.7; box-shadow: 0 0 4px var(--accent-cyan); }
}

.stage-pill {
  background: #0b0d16; border: 1px solid #1a1d2e;
  border-radius: 8px; padding: 8px 10px; font-size: 11px;
  display: flex; align-items: center; gap: 8px; transition: all 0.25s;
}
.stage-pill.pending { color: #5a6480; }
.stage-pill.active {
  background: rgba(56, 189, 248, 0.1); border-color: var(--accent-cyan);
  color: #fff; box-shadow: 0 0 12px rgba(56, 189, 248, 0.2); font-weight: 700;
}
.stage-pill.completed {
  background: rgba(0, 240, 144, 0.08); border-color: rgba(0, 240, 144, 0.4);
  color: #bbf7d0; font-weight: 600;
}

/* 7-Day Matrix Day Card Styles */
.day-card {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 12px; padding: 18px 20px; transition: border-color 0.2s, opacity 0.2s;
}
.day-card.active-day { border-left: 4px solid var(--accent-cyan); }
.day-card.disabled-day {
  opacity: 0.55; border-left: 4px solid #3a415a;
}
.day-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid #141724;
}
.day-title { font-size: 15px; font-weight: 800; display: flex; align-items: center; gap: 8px; color: #fff; }
.day-badge {
  font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px;
  background: rgba(56, 189, 248, 0.1); color: var(--accent-cyan); border: 1px solid rgba(56, 189, 248, 0.2);
}

/* Custom Cyber Modal */
.modal-overlay {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(5, 6, 12, 0.82);
  backdrop-filter: blur(16px);
  display: flex; align-items: center; justify-content: center;
  z-index: 9999;
  opacity: 0; visibility: hidden;
  transition: opacity 0.25s cubic-bezier(0.16, 1, 0.3, 1), visibility 0.25s;
}
.modal-overlay.active { opacity: 1; visibility: visible; }
.modal-dialog {
  background: linear-gradient(145deg, #131625 0%, #0c0d15 100%);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 20px; padding: 32px; width: 90%; max-width: 480px;
  box-shadow: 0 25px 60px -15px rgba(0, 0, 0, 0.85), 0 0 45px -10px rgba(255, 51, 102, 0.3);
  transform: scale(0.92) translateY(12px);
  transition: transform 0.28s cubic-bezier(0.16, 1, 0.3, 1);
  position: relative; overflow: hidden;
}
.modal-overlay.active .modal-dialog { transform: scale(1) translateY(0); }
.modal-dialog::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, #ff3366, #38bdf8, #00f090);
}
.modal-icon-badge {
  width: 60px; height: 60px; border-radius: 18px;
  background: rgba(255, 51, 102, 0.12); border: 1px solid rgba(255, 51, 102, 0.3);
  display: flex; align-items: center; justify-content: center;
  font-size: 28px; margin: 0 auto 18px auto;
  box-shadow: 0 0 25px rgba(255, 51, 102, 0.25);
}
.modal-title { font-size: 20px; font-weight: 800; text-align: center; color: #fff; margin-bottom: 8px; }
.modal-subtitle { font-size: 13px; color: var(--text-muted); text-align: center; line-height: 1.5; margin-bottom: 22px; }
.modal-summary-box { background: #090a12; border: 1px solid #1c1f32; border-radius: 12px; padding: 14px 16px; margin-bottom: 24px; }
.modal-summary-item { display: flex; justify-content: space-between; align-items: center; font-size: 12px; padding: 6px 0; border-bottom: 1px solid #141724; }
.modal-summary-item:last-child { border-bottom: none; }
.modal-summary-label { color: var(--text-muted); font-weight: 600; }
.modal-summary-val { color: #fff; font-weight: 700; text-align: right; max-width: 65%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.modal-actions { display: grid; grid-template-columns: 1fr 1.3fr; gap: 12px; }
.btn-modal-cancel {
  background: #191c2c; color: #b4bccf; border: 1px solid #282d45;
  border-radius: 10px; padding: 12px; font-weight: 600; font-size: 13px;
  cursor: pointer; transition: all 0.2s;
}
.btn-modal-cancel:hover { background: #22273e; color: #fff; }
.btn-modal-confirm {
  background: linear-gradient(135deg, #ff3366, #e6004c);
  color: #fff; border: none; border-radius: 10px; padding: 12px 18px;
  font-weight: 700; font-size: 13px; cursor: pointer;
  box-shadow: 0 4px 20px rgba(255, 51, 102, 0.35); transition: all 0.2s;
  display: flex; align-items: center; justify-content: center; gap: 6px;
}
.btn-modal-confirm:hover { opacity: 0.94; transform: translateY(-1px); box-shadow: 0 6px 25px rgba(255, 51, 102, 0.5); }

/* Neon Toasts */
.toast-container {
  position: fixed; bottom: 24px; right: 24px; z-index: 10000;
  display: flex; flex-direction: column; gap: 10px; max-width: 380px;
}
.toast {
  background: #11131e; border: 1px solid #25293d;
  border-radius: 12px; padding: 14px 18px; color: #fff;
  font-size: 13px; font-weight: 600; display: flex; align-items: center; gap: 12px;
  box-shadow: 0 10px 30px rgba(0,0,0,0.6);
  animation: toastIn 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  position: relative; overflow: hidden; cursor: pointer;
}
.toast.success { border-color: rgba(0, 240, 144, 0.4); box-shadow: 0 10px 30px rgba(0, 240, 144, 0.15); }
.toast.error { border-color: rgba(255, 51, 102, 0.4); box-shadow: 0 10px 30px rgba(255, 51, 102, 0.15); }
.toast.info { border-color: rgba(56, 189, 248, 0.4); box-shadow: 0 10px 30px rgba(56, 189, 248, 0.15); }
.toast::after {
  content: ""; position: absolute; bottom: 0; left: 0; height: 2px;
  background: var(--accent-cyan); width: 100%;
  animation: toastProgress 4s linear forwards;
}
.toast.success::after { background: var(--accent-green); }
.toast.error::after { background: var(--accent-red); }
@keyframes toastIn { from { opacity: 0; transform: translateY(20px) scale(0.95); } to { opacity: 1; transform: translateY(0) scale(1); } }
@keyframes toastProgress { from { width: 100%; } to { width: 0%; } }

.day-grid {
  display: grid;
  grid-template-columns: 2.8fr 1.5fr 1fr 1fr;
  gap: 12px;
  align-items: center;
}

/* ── COMPREHENSIVE RESPONSIVE SUITE (PHONES, TABLETS, DESKTOPS) ───────────── */

/* Table Horizontal Touch-Scroll */
.table-scroll-wrapper {
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: thin;
  scrollbar-color: #282d45 transparent;
  margin-bottom: 8px;
}
.table-scroll-wrapper::-webkit-scrollbar { height: 6px; }
.table-scroll-wrapper::-webkit-scrollbar-thumb { background: #282d45; border-radius: 3px; }

/* Medium Laptops & Large Tablets (<= 1180px) */
@media (max-width: 1180px) {
  header {
    padding: 12px 18px;
    flex-wrap: wrap;
    gap: 12px;
  }
  .nav-tabs {
    order: 3;
    width: 100%;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    white-space: nowrap;
    padding-bottom: 4px;
    scrollbar-width: none;
  }
  .nav-tabs::-webkit-scrollbar { display: none; }
  .grid-2 {
    grid-template-columns: 1fr;
    gap: 18px;
  }
  .day-grid {
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .day-grid .form-group:first-child {
    grid-column: 1 / -1;
  }
  #pipeline-stages-grid {
    grid-template-columns: repeat(3, 1fr) !important;
  }
}

/* Tablets & Mobile Phones (<= 768px) */
@media (max-width: 768px) {
  .container {
    padding: 16px 12px;
  }
  .card {
    padding: 18px 14px;
    border-radius: 14px;
    margin-bottom: 16px;
  }
  .card-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }
  .card-header .btn-secondary,
  .card-header .btn-primary {
    width: 100% !important;
    max-width: 100% !important;
  }
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }
  .stat-box {
    padding: 14px 12px;
    border-radius: 10px;
  }
  .stat-val {
    font-size: 22px !important;
  }
  .controls-row {
    grid-template-columns: 1fr;
    gap: 10px;
  }
  .day-grid {
    grid-template-columns: 1fr;
    gap: 10px;
  }
  .day-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  #pipeline-stages-grid {
    grid-template-columns: 1fr 1fr !important;
  }
  .diag-card {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .modal-dialog {
    width: 95% !important;
    max-width: 95% !important;
    padding: 22px 16px;
    border-radius: 16px;
  }
  .modal-actions {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  .toast-container {
    bottom: 16px;
    right: 14px;
    left: 14px;
    max-width: calc(100% - 28px);
  }
  .btn-primary, .btn-secondary {
    padding: 12px 14px;
    font-size: 13px;
    max-width: 100% !important;
  }
  .video-table {
    min-width: 560px;
  }
  .sched-banner-actions {
    width: 100% !important;
    display: flex;
    flex-direction: column !important;
    gap: 8px !important;
  }
  .sched-banner-actions button {
    width: 100% !important;
    margin: 0 !important;
  }
}

/* Small Smart Phones (<= 480px) */
@media (max-width: 480px) {
  header {
    padding: 10px 14px;
  }
  .brand-title { font-size: 14px; }
  .brand-sub { font-size: 10px; }
  .user-profile-pill {
    padding: 3px 8px;
    font-size: 11px;
  }
  .tab-btn {
    padding: 6px 10px;
    font-size: 12px;
  }
  .auth-card {
    padding: 28px 18px;
    border-radius: 16px;
  }
  .auth-title {
    font-size: 19px;
  }
  #pipeline-stages-grid {
    grid-template-columns: 1fr !important;
  }
}
</style>
</head>
<body>

<!-- AUTH PORTAL (DEDICATED LOGIN ONLY) -->
<div id="auth-view" class="auth-wrapper">
  <div class="auth-card">
    <div class="auth-header">
      <div class="auth-logo-badge"><svg class="svg-icon" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg></div>
      <div class="auth-title">AI Content Machine</div>
      <div class="auth-sub">Secure Studio & Key Vault Portal</div>
    </div>

    <form id="auth-form" onsubmit="handleLoginSubmit(event)">
      <div class="form-group">
        <label for="auth-username">Administrator Username</label>
        <input type="text" id="auth-username" name="username" class="text-input" placeholder="admin" required autocomplete="username">
      </div>

      <div class="form-group">
        <label for="auth-password">Password</label>
        <input type="password" id="auth-password" name="password" class="text-input" placeholder="••••••••••••" required autocomplete="current-password">
      </div>

      <button type="submit" id="btn-auth-submit" class="btn-primary" style="margin-top:12px;">
        <span>Sign In to Studio</span>
      </button>
    </form>
  </div>
</div>

<!-- MAIN DASHBOARD (PROTECTED) -->
<div id="main-dashboard-view" style="display:none;">
  <header>
    <div class="brand">
      <div class="logo-icon">
        <svg class="svg-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>
      </div>
      <div>
        <div class="brand-title">AI Content Machine</div>
        <div class="brand-sub">
          <span class="user-dot"></span>
          <span>Google Flow 3.5 Flash Engine</span>
        </div>
      </div>
    </div>
    <div class="nav-tabs">
      <button class="tab-btn active" onclick="switchTab('studio')">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>
        <span>Studio</span>
      </button>
      <button class="tab-btn" onclick="switchTab('analytics')">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>
        <span>Analytics</span>
      </button>
      <button class="tab-btn" onclick="switchTab('scheduler')">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/></svg>
        <span>Scheduler</span>
      </button>
      <button class="tab-btn" onclick="switchTab('apis')">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/></svg>
        <span>API Vault</span>
      </button>
      <button class="tab-btn" onclick="switchTab('security')">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
        <span>Security</span>
      </button>
      <button class="tab-btn" onclick="switchTab('storage')">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
        <span>Storage</span>
      </button>
    </div>
    <div style="display:flex;align-items:center;gap:12px;">
      <div class="user-profile-pill">
        <span class="user-dot"></span>
        <span id="user-display-name" style="color:#fff;">admin</span>
        <span id="user-admin-badge" style="color:var(--accent-cyan);font-size:11px;">Admin</span>
      </div>
      <button onclick="confirmLogoutUser()" class="btn-logout" title="Sign out of dashboard">
        <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/></svg>
        <span>Logout</span>
      </button>
    </div>
  </header>

  <div class="container">

    <!-- TAB 1: STUDIO (GENERATOR) -->
    <div id="tab-studio" class="tab-content active">
      <div class="grid-2">
        <div>
          <div class="card">
            <div class="card-header">
              <div class="card-title">
                <svg class="svg-icon" width="16" height="16" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>
                <span>Video Prompt & Batch Studio</span>
              </div>
              <span class="status-pill status-success">● Flow Active</span>
            </div>

            <div class="form-group">
              <label for="prompt-input">Target Topic / Prompt <span style="color:var(--accent-red);font-weight:800;">* Required</span></label>
              <textarea id="prompt-input" name="prompt" class="prompt-area" oninput="validateStudioForm()" placeholder="Enter your custom topic or niche (e.g. '5 Ancient Mysteries Science Still Cannot Solve', 'Mind-Blowing Deep Sea Creatures', 'Secret Wealth Hacks')..."></textarea>
            </div>

            <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;font-weight:700;">TOPIC INSPIRATION PRESETS:</div>
            <div class="chips">
              <button type="button" class="chip" onclick="setPrompt('5 Secrets About the Deep Ocean Nobody Has Seen')">#DeepOcean</button>
              <button type="button" class="chip" onclick="setPrompt('Greek Gods Who Would Totally Destroy Modern Weapons')">#EpicMythology</button>
              <button type="button" class="chip" onclick="setPrompt('Psychology Tricks That Make Anyone Agree With You')">#DarkPsychology</button>
              <button type="button" class="chip" onclick="setPrompt('Philippine Legendary Creatures That Actually Had Real Sightings')">#PinoyFolklore</button>
              <button type="button" class="chip" onclick="setPrompt('Mind-Blowing AI Tools in 2026 That Feel Illegal to Know')">#FutureAI</button>
              <button type="button" class="chip" onclick="setPrompt('Dark Historical Events School Kept Secret From You')">#DarkHistory</button>
            </div>

            <div class="controls-row">
              <div class="form-group" style="min-width:180px;">
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">
                  <label for="video-count" style="margin:0;">Videos Count <span style="color:var(--accent-red);font-weight:800;">*</span></label>
                  <span id="pill-count-display" style="font-size:11px;font-weight:700;color:var(--accent-cyan);">1 Video</span>
                </div>
                <input type="number" id="video-count" name="video_count" class="text-input" min="1" max="100" value="1" oninput="onVideoCountChange(this.value)" placeholder="Enter 1 to 100">
                <div class="count-pills">
                  <button type="button" class="count-pill-btn active" onclick="selectQuickCount(1)">1</button>
                  <button type="button" class="count-pill-btn" onclick="selectQuickCount(5)">5</button>
                  <button type="button" class="count-pill-btn" onclick="selectQuickCount(10)">10</button>
                  <button type="button" class="count-pill-btn" onclick="selectQuickCount(20)">20</button>
                  <button type="button" class="count-pill-btn" onclick="selectQuickCount(40)" title="40-Video Daily Content Pack">40 (Daily Pack)</button>
                </div>
              </div>
              <div class="form-group">
                <label for="video-duration">Video Duration <span style="color:var(--accent-red);font-weight:800;">*</span></label>
                <select id="video-duration" name="video_duration" class="select-input" onchange="validateStudioForm()">
                  <option value="30">30s (Shorts/Reels)</option>
                  <option value="60" selected>60s (Standard Viral)</option>
                  <option value="90">90s (Extended Story)</option>
                </select>
              </div>
              <div class="form-group" style="position:relative;">
                <label for="art-style-search">Art Style <span style="color:var(--accent-red);font-weight:800;">*</span></label>
                
                <!-- Underlying Hidden Select for Data Compatibility -->
                <select id="art-style" name="art_style" style="display:none;" onchange="validateStudioForm()">
                  <option value="auto" selected>Auto-Rotate (Recommended)</option>
                </select>

                <!-- Custom Searchable Trigger -->
                <div id="art-style-trigger" class="searchable-select-trigger" onclick="toggleArtStyleDropdown(event)" tabindex="0" role="combobox" aria-expanded="false" aria-haspopup="listbox">
                  <div id="art-style-selected-display" style="display:flex;align-items:center;gap:8px;overflow:hidden;flex:1;">
                    <span id="art-style-selected-icon" style="font-size:16px;">🔄</span>
                    <div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
                      <span id="art-style-selected-name" style="font-weight:700;color:#fff;font-size:12px;">Auto-Rotate</span>
                      <span id="art-style-selected-badge" style="font-size:10px;color:var(--accent-cyan);margin-left:4px;">(Cycles 60 Vids)</span>
                    </div>
                  </div>
                  <span id="art-style-chevron" style="font-size:10px;color:var(--text-muted);transition:transform 0.2s;">▼</span>
                </div>

                <!-- Searchable Popup Panel -->
                <div id="art-style-popup" class="searchable-select-popup">
                  <div style="padding:8px 10px;border-bottom:1px solid #1c2033;background:#090a12;">
                    <div style="position:relative;">
                      <span style="position:absolute;left:9px;top:50%;transform:translateY(-50%);font-size:11px;color:var(--text-muted);pointer-events:none;">🔍</span>
                      <input type="text" id="art-style-search" class="text-input" style="padding:6px 10px 6px 26px;font-size:11px;border-radius:6px;background:#111422;border:1px solid #23283f;" placeholder="Type to search styles..." oninput="filterArtStyles(this.value)" autocomplete="off">
                    </div>
                  </div>
                  <div id="art-style-options-list" class="searchable-options-list" role="listbox">
                    <!-- Injected dynamically by JS -->
                  </div>
                </div>
              </div>
            </div>

            <!-- Daily Scheduler Queue Checkbox & Flow Token Budget Indicator -->
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px;">
              <div style="padding:10px 12px;background:#0c0f1d;border-radius:8px;border:1px solid #1f253d;display:flex;align-items:center;justify-content:space-between;">
                <label for="cfg-auto-queue" style="margin:0;font-size:12px;font-weight:700;color:#fff;cursor:pointer;display:flex;align-items:center;gap:8px;">
                  <input type="checkbox" id="cfg-auto-queue" style="width:16px;height:16px;accent-color:var(--accent-cyan);cursor:pointer;">
                  <span>Auto-Enroll in Daily Schedule</span>
                </label>
                <span style="font-size:10px;color:var(--accent-cyan);font-weight:700;padding:2px 6px;border-radius:4px;background:rgba(0,212,255,0.12);">1 Post/Day</span>
              </div>

              <div id="token-budget-indicator" style="padding:10px 12px;background:rgba(0,212,255,0.05);border-radius:8px;border:1px solid rgba(0,212,255,0.18);display:flex;align-items:center;gap:8px;color:var(--accent-cyan);font-size:11px;font-weight:600;">
                <svg class="svg-icon" width="13" height="13" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
                <span id="token-budget-text">Flow Budget: ~50 tokens ($0.00001) for 1 video</span>
              </div>
            </div>

            <!-- Dynamic Form Validation Hint -->
            <div id="studio-validation-hint" style="font-size:12px;margin-bottom:14px;padding:9px 12px;border-radius:8px;background:#090a10;border:1px solid #1c1f32;color:var(--text-muted);display:flex;align-items:center;gap:6px;">
              <span style="color:var(--accent-amber);">Enter a topic prompt above to unlock Generation & Dry Run buttons.</span>
            </div>

            <button id="btn-generate" class="btn-primary btn-disabled" onclick="handleGenerateClick(false)" disabled>
              <svg class="svg-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>
              <span>Generate & Auto-Post to FB, TikTok, YT</span>
            </button>
            <button id="btn-dryrun" class="btn-secondary btn-disabled" onclick="handleGenerateClick(true)" disabled>
              <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>
              <span>Test Run (Dry Run — Video Created Without Uploading)</span>
            </button>
            <button id="btn-cancel" class="btn-secondary" onclick="confirmCancelGeneration()" style="display:none;margin-top:10px;background:rgba(244,63,94,0.14);color:var(--accent-red);border-color:rgba(244,63,94,0.35);font-weight:700;">
              <svg class="svg-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/></svg>
              <span>Cancel Current Generation Batch</span>
            </button>
          </div>

          <!-- Active Features Badge Card -->
          <div class="card" style="border-left: 3px solid var(--accent-green);">
            <div class="card-title" style="margin-bottom:10px;">
              <svg class="svg-icon" width="16" height="16" style="color:var(--accent-green);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
              <span>Anti-AI Quality & Guard Protocols</span>
            </div>
            <ul style="font-size:12px;color:var(--text-secondary);margin-left:18px;line-height:1.8;">
              <li>Metadata Sanitizer (strips synthetic tags from MP4/MKV)</li>
              <li>Dynamic Ken Burns camera motion with cinematic film grain</li>
              <li>Anti-AI-slop retention script formatting</li>
              <li>Word-by-word synced viral captions</li>
              <li>Smart voiceover ducking over background audio</li>
              <li>Zero-Storage auto cleanup upon successful upload</li>
            </ul>
          </div>
        </div>

        <!-- Right Side: Pipeline Monitor & Live Logs -->
        <div>
          <!-- Visual Pipeline Loading & Progress Tracker -->
          <div id="pipeline-monitor-card" class="card" style="border-left: 4px solid var(--accent-cyan);margin-bottom:16px;">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
              <div style="display:flex;align-items:center;gap:10px;">
                <span id="pipeline-beacon" class="beacon-idle"></span>
                <div>
                  <div id="pipeline-title" style="font-weight:800;font-size:15px;color:#fff;">Pipeline Idle</div>
                  <div id="pipeline-desc" style="font-size:11px;color:var(--text-muted);margin-top:2px;">Waiting for generation trigger... Enter a prompt and click Generate!</div>
                </div>
              </div>
              <div style="text-align:right;">
                <div id="pipeline-percent-badge" style="font-size:22px;font-weight:800;color:var(--accent-cyan);font-family:'JetBrains Mono',monospace;">0%</div>
                <div style="display:flex;align-items:center;gap:8px;justify-content:flex-end;margin-top:2px;">
                  <button id="btn-cancel-monitor" onclick="confirmCancelGeneration()" class="btn-secondary" style="width:auto;margin:0;padding:3px 8px;font-size:10px;background:rgba(244,63,94,0.12);color:var(--accent-red);border-color:rgba(244,63,94,0.3);display:none;">
                    <svg class="svg-icon" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/></svg> Cancel
                  </button>
                  <span id="pipeline-timer" style="font-size:11px;color:var(--text-muted);font-family:'JetBrains Mono',monospace;">00:00</span>
                  <span id="pipeline-countdown" class="badge" style="background:#191c2c;color:var(--text-muted);font-size:10px;border:1px solid #29304c;">ETA: Idle</span>
                </div>
              </div>
            </div>

            <!-- Progress Bar -->
            <div style="background:#090a12;border:1px solid #1a1e2e;height:8px;border-radius:4px;overflow:hidden;margin-bottom:14px;position:relative;">
              <div id="pipeline-progress-bar" style="height:100%;width:0%;background:linear-gradient(90deg, #ff3366, #38bdf8, #00f090);border-radius:4px;transition:width 0.4s ease-out;"></div>
            </div>

            <!-- 6 Stage Step Badges Grid -->
            <div id="pipeline-stages-grid" style="display:grid;grid-template-columns:repeat(3, 1fr);gap:8px;">
              <!-- Rendered dynamically by JS -->
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div style="display:flex;align-items:center;gap:8px;">
                <div class="card-title">
                  <svg class="svg-icon" width="15" height="15" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/></svg>
                  <span>Execution Telemetry Console</span>
                </div>
                <span id="console-live-badge" class="badge badge-queue">● Live Stream</span>
              </div>
              <button id="btn-refresh-console" onclick="refreshLogs(true)" class="btn-secondary" style="width:auto;margin:0;padding:4px 10px;font-size:11px;">
                <span class="refresh-icon">
                  <svg class="svg-icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg>
                </span>
                <span>Refresh</span>
              </button>
            </div>
            <div id="console-logs" class="console-box" style="height:210px;">
              <div style="color:var(--text-muted);">Waiting for generation trigger... Enter a prompt and click Generate!</div>
            </div>
          </div>

          <div class="card">
            <div class="card-title" style="margin-bottom:10px;">
              <svg class="svg-icon" width="15" height="15" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>
              <span>Multi-Platform Distribution</span>
            </div>
            <div style="font-size:12px;line-height:2;color:var(--text-secondary);">
              <div><strong>YouTube</strong>: 16:9 Landscape Video + 9:16 Shorts</div>
              <div><strong>Facebook</strong>: Page Video + High-Retention Reels</div>
              <div><strong>TikTok</strong>: Portrait FYP Video</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- TAB 2: ANALYTICS -->
    <div id="tab-analytics" class="tab-content">
      <div class="stats-grid">
        <div class="stat-box">
          <div id="stat-total-videos" class="stat-val">0</div>
          <div class="stat-lbl">Total Videos Made</div>
        </div>
        <div class="stat-box">
          <div id="stat-yt-posts" class="stat-val">0</div>
          <div class="stat-lbl">YouTube Uploads</div>
        </div>
        <div class="stat-box">
          <div id="stat-fb-posts" class="stat-val">0</div>
          <div class="stat-lbl">Facebook Posts</div>
        </div>
        <div class="stat-box">
          <div id="stat-tt-posts" class="stat-val">0</div>
          <div class="stat-lbl">TikTok Posts</div>
        </div>
      </div>

      <!-- Token & AI Efficiency Cards -->
      <div class="card" style="border-left:3px solid var(--accent-cyan);">
        <div class="card-header">
          <div class="card-title">
            <svg class="svg-icon" width="16" height="16" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
            <span>Token Budget & AI Cost Economy</span>
          </div>
          <span class="status-pill status-pending">Single-Pass Flash Engine</span>
        </div>
        <div class="stats-grid" style="margin-bottom:0;">
          <div class="stat-box" style="background:#0c0e17;">
            <div id="stat-tokens-spent" class="stat-val" style="font-size:24px;color:var(--accent-cyan);">0</div>
            <div class="stat-lbl">Total Tokens Spent</div>
          </div>
          <div class="stat-box" style="background:#0c0e17;">
            <div id="stat-avg-tokens" class="stat-val" style="font-size:24px;color:#a3e635;">0</div>
            <div class="stat-lbl">Avg. Tokens / Video</div>
          </div>
          <div class="stat-box" style="background:#0c0e17;">
            <div id="stat-est-cost" class="stat-val" style="font-size:24px;color:#facc15;">$0.0000</div>
            <div class="stat-lbl">Real Total API Cost</div>
          </div>
          <div class="stat-box" style="background:#0c0e17;">
            <div id="stat-cost-per-vid" class="stat-val" style="font-size:24px;color:var(--accent-green);">$0.0000</div>
            <div class="stat-lbl">Real Cost / Video</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div class="card-title">
            <svg class="svg-icon" width="16" height="16" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M7 3v18"/><path d="M3 7.5h4"/><path d="M3 12h18"/><path d="M3 16.5h4"/><path d="M17 3v18"/><path d="M17 7.5h4"/><path d="M17 16.5h4"/></svg>
            <span>Production History</span>
          </div>
          <button id="btn-refresh-analytics" onclick="loadAnalyticsData(true)" class="btn-secondary" style="width:auto;margin:0;padding:6px 14px;">
            <span class="refresh-icon"><svg class="svg-icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg></span>
            <span>Refresh</span>
          </button>
        </div>
        <div style="overflow-x:auto;">
          <table class="video-table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Title / Niche</th>
                <th>Style / Genre</th>
                <th>Platform Links</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody id="history-rows">
              <tr><td colspan="5" style="text-align:center;color:var(--text-muted);">Loading history...</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- TAB 3: SCHEDULER -->
    <div id="tab-scheduler" class="tab-content">
      <!-- Master Control Banner -->
      <div class="card" style="border-left: 3px solid var(--accent-cyan);margin-bottom:20px;">
        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:14px;">
          <div>
            <div class="card-title">
              <svg class="svg-icon" width="16" height="16" style="color:var(--accent-cyan);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/></svg>
              <span>Weekly Auto-Posting Matrix</span>
            </div>
            <div style="font-size:12px;color:var(--text-muted);margin-top:4px;">
              Configure automated posting times for each day of the week.
            </div>
          </div>
          <div class="sched-banner-actions" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <button id="btn-toggle-daemon" onclick="confirmToggleDaemon()" class="btn-secondary" style="width:auto;margin:0;padding:7px 13px;font-size:12px;">
              <span>Autopilot Daemon: Active</span>
            </button>
            <button id="btn-run-today" onclick="confirmRunToday()" class="btn-secondary" style="width:auto;margin:0;padding:7px 13px;background:rgba(244,63,94,0.1);color:var(--accent-red);border-color:rgba(244,63,94,0.25);font-size:12px;">
              <span>Run Today's Slot</span>
            </button>
            <button id="btn-save-sched" onclick="confirmSaveWeeklySchedule()" class="btn-primary" style="width:auto;margin:0;padding:7px 16px;font-size:12px;">
              <span>Save Schedule</span>
            </button>
          </div>
        </div>

        <!-- Weekly Summary Metrics -->
        <div style="display:flex;gap:20px;margin-top:16px;padding-top:14px;border-top:1px solid #171926;font-size:12px;flex-wrap:wrap;">
          <div style="color:var(--text-muted);">
            Active Days: <strong id="sched-active-days-count" style="color:var(--accent-green);">7 / 7 Days</strong>
          </div>
          <div style="color:var(--text-muted);">
            Total Weekly Posting Slots: <strong id="sched-total-weekly-quota" style="color:var(--accent-cyan);">14 Slots / Week</strong>
          </div>
          <div style="color:var(--text-muted);">
            Auto-Uploads: <strong style="color:#fff;">YouTube & Facebook</strong>
          </div>
        </div>
      </div>

      <!-- 7-Day Matrix Container -->
      <div id="weekly-days-container" style="display:flex;flex-direction:column;gap:14px;">
        <!-- Day cards rendered dynamically by JS -->
      </div>

      <!-- Daily Deployment Queue Section -->
      <div class="card" style="border-left: 3px solid var(--accent-green);margin-top:20px;">
        <div class="card-header" style="flex-wrap:wrap;gap:12px;">
          <div>
            <div class="card-title">
              <svg class="svg-icon" width="16" height="16" style="color:var(--accent-green);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/></svg>
              <span>Daily Campaign Deployment Queue</span>
              <span id="queue-count-badge" class="badge badge-queue">0 Queued</span>
            </div>
            <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">
              Videos generated from 40-pack single-prompt batches enrolled to auto-post daily.
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <button id="btn-refresh-queue" onclick="loadScheduledQueue(true)" class="btn-secondary" style="width:auto;margin:0;padding:6px 12px;font-size:11px;">
              <span class="refresh-icon"><svg class="svg-icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg></span>
              <span>Refresh Queue</span>
            </button>
            <button id="btn-deploy-next" onclick="confirmDeployNextQueueVideo()" class="btn-primary" style="width:auto;margin:0;padding:6px 14px;font-size:11px;background:var(--brand-gradient);">
              <span>Deploy Next Video Now</span>
            </button>
            <button id="btn-clear-queue" onclick="confirmClearQueue()" class="btn-secondary" style="width:auto;margin:0;padding:6px 12px;font-size:11px;color:var(--accent-red);border-color:rgba(244,63,94,0.3);">
              <span>Clear Queue</span>
            </button>
          </div>
        </div>

        <div style="display:flex;gap:16px;margin:12px 0 16px 0;padding:10px 14px;background:#090a12;border-radius:8px;border:1px solid #1a1e30;font-size:12px;flex-wrap:wrap;">
          <div>Total in Campaign: <strong id="queue-stat-total" style="color:#fff;">0</strong></div>
          <div>Pending Auto-Post: <strong id="queue-stat-pending" style="color:var(--accent-cyan);">0</strong></div>
          <div>Successfully Deployed: <strong id="queue-stat-deployed" style="color:var(--accent-green);">0</strong></div>
        </div>

        <div style="overflow-x:auto;">
          <table class="video-table">
            <thead>
              <tr>
                <th>Day / Slot</th>
                <th>Video Title</th>
                <th>Theme / Prompt</th>
                <th>Art Style</th>
                <th>Target</th>
                <th>Status</th>
                <th>Enrolled Date</th>
              </tr>
            </thead>
            <tbody id="queue-table-body">
              <tr>
                <td colspan="7" style="text-align:center;color:var(--text-muted);padding:24px;">No videos currently queued. Check "Auto-Enroll in Daily Schedule" in the Studio to schedule a 40-video batch!</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div style="margin-top:20px;display:flex;justify-content:flex-end;">
        <button id="btn-save-sched-bottom" onclick="confirmSaveWeeklySchedule()" class="btn-primary" style="max-width:280px;">
          Save All 7-Day Settings
        </button>
      </div>
    </div>

    <!-- TAB 4: API VAULT & DIAGNOSTICS -->
    <div id="tab-apis" class="tab-content">
      <div class="card" style="border-left: 3px solid var(--accent-purple);">
        <div class="card-header">
          <div>
            <div class="card-title">
              <svg class="svg-icon" width="16" height="16" style="color:var(--accent-purple);" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/></svg>
              <span>Encrypted Key Vault & Health Diagnostics</span>
            </div>
            <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">
              Keys are encrypted with AES-128/256 PBKDF2 into SQLite and never stored in plaintext .env.
            </div>
          </div>
          <button id="btn-health-check" onclick="runHealthCheck()" class="btn-secondary" style="width:auto;margin:0;padding:7px 14px;">
            <svg class="svg-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
            <span>Test All APIs Now</span>
          </button>
        </div>

        <div id="diag-results" style="margin-top:16px;">
          <div class="diag-card">
            <div>
              <div class="diag-title">Google Flow / Gemini AI API</div>
              <div style="font-size:11px;color:var(--text-muted);">Used for script writing, anti-AI retention hooks, and social SEO captions</div>
            </div>
            <div id="diag-gemini" class="diag-status" style="color:var(--text-muted);">Testing...</div>
          </div>
          <div class="diag-card">
            <div>
              <div class="diag-title">Pexels Stock Footage API</div>
              <div style="font-size:11px;color:var(--text-muted);">Used for downloading free HD 1080p stock videos</div>
            </div>
            <div id="diag-pexels" class="diag-status" style="color:var(--text-muted);">Testing...</div>
          </div>
          <div class="diag-card">
            <div>
              <div class="diag-title">YouTube Data API v3</div>
              <div style="font-size:11px;color:var(--text-muted);">Used for auto-posting landscape videos and YouTube Shorts (client_secret.json)</div>
            </div>
            <div id="diag-youtube" class="diag-status" style="color:var(--text-muted);">Testing...</div>
          </div>
          <div class="diag-card">
            <div>
              <div class="diag-title">Facebook Page Graph API</div>
              <div style="font-size:11px;color:var(--text-muted);">Used for uploading videos and Facebook Reels to your Page</div>
            </div>
            <div id="diag-fb" class="diag-status" style="color:var(--text-muted);">Testing...</div>
          </div>
          <div class="diag-card">
            <div>
              <div class="diag-title">TikTok Content Posting API</div>
              <div style="font-size:11px;color:var(--text-muted);">Used for auto-posting vertical videos to your TikTok account</div>
            </div>
            <div id="diag-tt" class="diag-status" style="color:var(--text-muted);">Testing...</div>
          </div>
        </div>
      </div>

      <!-- Key Vault Form -->
      <div class="card">
        <div class="card-title" style="margin-bottom:16px;">Manage Secure Vault Keys</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:16px;">
          <div class="form-group">
            <label for="cfg-gemini">Google Gemini API Key</label>
            <input type="password" id="cfg-gemini" name="gemini_key" class="text-input" placeholder="AIzaSy...">
          </div>
          <div class="form-group">
            <label for="cfg-gemini-model">Gemini Model</label>
            <select id="cfg-gemini-model" name="gemini_model" class="select-input">
              <option value="gemini-3.5-flash" selected>gemini-3.5-flash (Recommended & Active)</option>
              <option value="gemini-3.1-flash-lite">gemini-3.1-flash-lite (Ultra Fast)</option>
              <option value="gemini-flash-lite-latest">gemini-flash-lite-latest</option>
              <option value="gemini-3.6-flash">gemini-3.6-flash</option>
              <option value="gemini-3.7-flash">gemini-3.7-flash</option>
              <option value="gemini-flash-latest">gemini-flash-latest</option>
            </select>
          </div>
          <div class="form-group">
            <label for="cfg-pexels">Pexels API Key</label>
            <input type="password" id="cfg-pexels" name="pexels_key" class="text-input" placeholder="Free key from pexels.com/api">
          </div>
          <div class="form-group">
            <label for="cfg-youtube-url">YouTube Channel URL</label>
            <input type="text" id="cfg-youtube-url" name="youtube_url" class="text-input" placeholder="https://www.youtube.com/@ctrlandme">
          </div>
          <div class="form-group">
            <label for="cfg-fb-token">Facebook Page Access Token</label>
            <input type="password" id="cfg-fb-token" name="fb_token" class="text-input" placeholder="Never-expiring page token">
          </div>
          <div class="form-group">
            <label for="cfg-fb-id">Facebook Page ID</label>
            <input type="text" id="cfg-fb-id" name="fb_id" class="text-input" placeholder="e.g. 812854001901137">
          </div>
          <div class="form-group">
            <label for="cfg-tt-token">TikTok Access Token</label>
            <input type="password" id="cfg-tt-token" name="tiktok_token" class="text-input" placeholder="Optional - TikTok posting token">
          </div>
          <div class="form-group" style="grid-column: 1 / -1;">
            <label for="cfg-youtube-secret">YouTube Client Secret JSON (Optional — paste JSON to update client_secret.json)</label>
            <textarea id="cfg-youtube-secret" name="youtube_secret" class="prompt-area" style="min-height:75px;font-family:monospace;font-size:12px;" placeholder='{"installed":{"client_id":"...","client_secret":"..."}} (Leave blank to use existing client_secret.json)'></textarea>
          </div>
        </div>

        <button id="btn-vault-save" onclick="confirmSaveVaultKeys()" class="btn-primary" style="max-width:260px;">
          Encrypt & Save to Vault
        </button>
      </div>
    </div>

    <!-- TAB 5: SECURITY & TEAM MANAGEMENT -->
    <div id="tab-security" class="tab-content">
      <div class="grid-2">
        <!-- Change Password -->
        <div class="card">
          <div class="card-title" style="margin-bottom:16px;">Change Account Password</div>
          <form onsubmit="handlePasswordChange(event)">
            <div class="form-group">
              <label for="pw-current">Current Password</label>
              <input type="password" id="pw-current" name="current_password" class="text-input" required autocomplete="current-password">
            </div>
            <div class="form-group">
              <label for="pw-new">New Password</label>
              <input type="password" id="pw-new" name="new_password" class="text-input" required minlength="6" autocomplete="new-password">
            </div>
            <div class="form-group">
              <label for="pw-confirm">Confirm New Password</label>
              <input type="password" id="pw-confirm" name="confirm_password" class="text-input" required minlength="6" autocomplete="new-password">
            </div>
            <button type="submit" class="btn-primary" style="max-width:240px;">Update Password</button>
          </form>
        </div>

        <!-- Create Secondary User (Admin Only) -->
        <div class="card" style="border-left:4px solid var(--accent-cyan);">
          <div class="card-title" style="margin-bottom:8px;">Create New Account</div>
          <p style="font-size:12px;color:var(--text-muted);margin-bottom:16px;">
            Public registration is closed. Only you can create authorized accounts from here.
          </p>
          <form onsubmit="handleCreateUser(event)">
            <div class="form-group">
              <label for="new-user-name">New Username</label>
              <input type="text" id="new-user-name" name="new_username" class="text-input" placeholder="e.g. editor_mark" required autocomplete="off">
            </div>
            <div class="form-group">
              <label for="new-user-email">Email Address</label>
              <input type="email" id="new-user-email" name="new_email" class="text-input" placeholder="editor@studio.com" required autocomplete="off">
            </div>
            <div class="form-group">
              <label for="new-user-pw">Temporary Password</label>
              <input type="password" id="new-user-pw" name="new_user_password" class="text-input" placeholder="••••••••••••" required minlength="6" autocomplete="new-password">
            </div>
            <button type="submit" class="btn-secondary" style="margin-top:0;">Create Account</button>
          </form>
        </div>
      </div>

      <!-- User List Table -->
      <div class="card">
        <div class="card-header">
          <div class="card-title">Authorized Accounts</div>
          <button id="btn-refresh-users" onclick="loadUsersList(true)" class="btn-secondary" style="width:auto;margin:0;padding:6px 14px;display:flex;align-items:center;gap:6px;"><span class="refresh-icon">↻</span> Refresh</button>
        </div>
        <div style="overflow-x:auto;">
          <table class="video-table">
            <thead>
              <tr>
                <th>Username</th>
                <th>Email</th>
                <th>Role</th>
                <th>Created Date</th>
                <th>Last Login</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody id="user-rows">
              <tr><td colspan="6" style="text-align:center;color:var(--text-muted);">Loading users...</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Audit Logs -->
      <div class="card">
        <div class="card-header">
          <div class="card-title">Security Audit Log</div>
          <button id="btn-refresh-audit" onclick="loadSecurityLogs(true)" class="btn-secondary" style="width:auto;margin:0;padding:6px 14px;display:flex;align-items:center;gap:6px;"><span class="refresh-icon">↻</span> Refresh</button>
        </div>
        <div style="overflow-x:auto;">
          <table class="video-table">
            <thead>
              <tr>
                <th>Event</th>
                <th>User</th>
                <th>IP Address</th>
                <th>Details</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody id="audit-log-rows">
              <tr><td colspan="5" style="text-align:center;color:var(--text-muted);">Loading logs...</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- TAB 6: STORAGE -->
    <div id="tab-storage" class="tab-content">
      <div class="card">
        <div class="card-title" style="margin-bottom:16px;">Zero-Storage Management</div>
        <p style="font-size:13px;color:var(--text-muted);margin-bottom:20px;line-height:1.6;">
          To prevent your computer storage from filling up, the machine deletes temporary video clips and scratch files after uploading.
        </p>

        <div class="stats-grid">
          <div class="stat-box">
            <div id="stat-current-storage" class="stat-val">0 MB</div>
            <div class="stat-lbl">Current Output Size</div>
          </div>
          <div class="stat-box">
            <div id="stat-saved-storage" class="stat-val">0 MB</div>
            <div class="stat-lbl">Total Disk Space Saved</div>
          </div>
        </div>

        <div style="margin-top:20px;">
          <button id="btn-clean-storage" onclick="confirmCleanStorage()" class="btn-primary" style="max-width:300px;background:#3b1e28;border:1px solid #75293d;">
            Clean All Scratch Media & Cache Now
          </button>
        </div>
      </div>
    </div>

  </div>
</div>

<!-- Custom Cyber Confirmation Modal -->
<div id="cyber-modal" class="modal-overlay">
  <div class="modal-dialog">
    <div id="modal-badge" class="modal-icon-badge">🚀</div>
    <div id="modal-title" class="modal-title">Launch Video Generation</div>
    <div id="modal-subtitle" class="modal-subtitle">Confirm parameters before processing</div>
    
    <div id="modal-summary" class="modal-summary-box"></div>
    
    <div class="modal-actions">
      <button onclick="closeCyberModal()" class="btn-modal-cancel">Cancel</button>
      <button id="modal-btn-confirm" class="btn-modal-confirm">Confirm & Launch</button>
    </div>
  </div>
</div>

<!-- Floating Toast Container -->
<div id="toast-container" class="toast-container"></div>

<script>
function getStoredToken() {
  let t = localStorage.getItem('ai_machine_token');
  if (!t && document.cookie) {
    const m = document.cookie.match(/(?:^|; )session_token=([^;]*)/);
    if (m) t = decodeURIComponent(m[1]);
  }
  return t || '';
}

let currentSessionToken = getStoredToken();
let currentModalCallback = null;

// ── AUTHENTICATION & STRICT UI MANAGEMENT ───────────────────────────────────

async function initApp() {
  currentSessionToken = getStoredToken();

  if (currentSessionToken) {
    try {
      const res = await fetch('/api/auth/me', {
        headers: { 'Authorization': 'Bearer ' + currentSessionToken }
      });
      if (res.status === 200) {
        const user = await res.json();
        // Strict verified session confirmed by server
        document.documentElement.classList.remove('no-session');
        document.documentElement.classList.add('has-stored-session');
        showDashboard(user);
        return;
      }
    } catch (e) {}
  }

  // Strict session invalidation if token was expired or missing
  currentSessionToken = '';
  localStorage.removeItem('ai_machine_token');
  document.cookie = "session_token=; Path=/; max-age=0; SameSite=Lax";
  showAuthView();
}

function showAuthView() {
  document.documentElement.classList.remove('has-stored-session');
  document.documentElement.classList.add('no-session');
  document.getElementById('auth-view').style.display = 'flex';
  document.getElementById('main-dashboard-view').style.display = 'none';
}

function showDashboard(user) {
  document.documentElement.classList.remove('no-session');
  document.documentElement.classList.add('has-stored-session');
  document.getElementById('auth-view').style.display = 'none';
  document.getElementById('main-dashboard-view').style.display = 'block';
  document.getElementById('user-display-name').innerText = user.username;
  document.getElementById('user-admin-badge').innerText = user.is_admin ? "Admin" : "Standard";
  initArtStyles();
  loadVaultKeys();
  loadAnalyticsData();
  pollProgress();
  validateStudioForm();
}

async function handleLoginSubmit(e) {
  e.preventDefault();
  const username = document.getElementById('auth-username').value.trim();
  const password = document.getElementById('auth-password').value;

  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const d = await res.json();

    if (res.status === 200 && d.status === 'success') {
      currentSessionToken = d.session_token;
      localStorage.setItem('ai_machine_token', currentSessionToken);
      document.cookie = `session_token=${currentSessionToken}; Path=/; SameSite=Lax; max-age=604800`;
      showToast("Signed in successfully!", "success");
      showDashboard(d.user);
    } else {
      showToast(d.message || "Invalid credentials", "error");
    }
  } catch (err) {
    showToast("Network or server error: " + err, "error");
  }
}

async function logoutUser() {
  try {
    await fetch('/api/auth/logout', {
      method: 'POST',
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
  } catch (e) {}
  currentSessionToken = '';
  localStorage.removeItem('ai_machine_token');
  document.cookie = "session_token=; Path=/; max-age=0; SameSite=Lax";
  showToast("Logged out securely", "info");
  showAuthView();
}

async function handlePasswordChange(e) {
  e.preventDefault();
  const current = document.getElementById('pw-current').value;
  const newPw = document.getElementById('pw-new').value;
  const confirmPw = document.getElementById('pw-confirm').value;

  if (newPw !== confirmPw) {
    showToast("New passwords do not match!", "warning");
    return;
  }

  try {
    const res = await fetch('/api/auth/change-password', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      },
      body: JSON.stringify({ current_password: current, new_password: newPw })
    });
    const d = await res.json();
    if (res.status === 200 && d.status === 'success') {
      showToast(d.message, "success");
      document.getElementById('pw-current').value = '';
      document.getElementById('pw-new').value = '';
      document.getElementById('pw-confirm').value = '';
      logoutUser();
    } else {
      showToast(d.message || "Password change failed", "error");
    }
  } catch (err) {
    showToast("Error: " + err, "error");
  }
}

async function handleCreateUser(e) {
  e.preventDefault();
  const username = document.getElementById('new-user-name').value.trim();
  const email = document.getElementById('new-user-email').value.trim();
  const password = document.getElementById('new-user-pw').value;

  try {
    const res = await fetch('/api/admin/create-user', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      },
      body: JSON.stringify({ username, email, password })
    });
    const d = await res.json();
    if (res.status === 200 && d.status === 'success') {
      showToast(`User '${username}' created successfully!`, "success");
      document.getElementById('new-user-name').value = '';
      document.getElementById('new-user-email').value = '';
      document.getElementById('new-user-pw').value = '';
      loadUsersList();
    } else {
      showToast(d.message || "User creation failed", "error");
    }
  } catch (err) {
    showToast("Error: " + err, "error");
  }
}

async function loadUsersList(isManual = false) {
  const btn = document.getElementById('btn-refresh-users');
  if (btn) btn.querySelector('.refresh-icon')?.classList.add('spinning');
  try {
    const res = await fetch('/api/admin/users', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    const users = await res.json();
    const tbody = document.getElementById('user-rows');
    if (!users || users.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);">No users found.</td></tr>';
      return;
    }
    tbody.innerHTML = users.map(u => `
      <tr>
        <td style="font-weight:700;">${u.username}</td>
        <td style="color:var(--text-muted);">${u.email}</td>
        <td><span class="badge ${u.is_admin ? 'badge-fb' : 'badge-dry'}">${u.is_admin ? 'Admin' : 'Standard'}</span></td>
        <td style="font-size:11px;color:var(--text-muted);">${(u.created_at || '').slice(0, 10)}</td>
        <td style="font-size:11px;color:var(--text-muted);">${(u.last_login || 'Never').replace('T', ' ').slice(0, 19)}</td>
        <td>
          ${u.is_admin ? '<span style="color:#666;font-size:11px;">(Primary Admin)</span>' : `<button onclick="deleteUser(${u.id}, '${u.username}')" style="background:#3b1e28;color:#ff5555;border:1px solid #75293d;padding:3px 8px;border-radius:4px;font-size:11px;cursor:pointer;">Delete</button>`}
        </td>
      </tr>
    `).join('');
    if (isManual) showToast("User accounts refreshed! 👥", "success", 1500);
  } catch (e) {
    if (isManual) showToast("Failed to refresh users: " + e, "error");
  } finally {
    if (btn) {
      setTimeout(() => btn.querySelector('.refresh-icon')?.classList.remove('spinning'), 400);
    }
  }
}

async function deleteUser(userId, username) {
  showCyberModal({
    icon: '⚠️',
    title: `Delete Account '${username}'?`,
    subtitle: 'This will permanently revoke access and wipe sessions for this account.',
    summaryItems: [
      { label: 'Username', value: username },
      { label: 'User ID', value: userId }
    ],
    confirmText: 'Delete User',
    confirmStyle: 'linear-gradient(135deg, #ff3366, #e6004c)',
    onConfirm: async () => {
      try {
        const res = await fetch('/api/admin/delete-user', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + currentSessionToken
          },
          body: JSON.stringify({ user_id: userId })
        });
        const d = await res.json();
        showToast(d.message, d.status === 'success' ? "success" : "error");
        loadUsersList();
      } catch (e) {
        showToast("Delete failed: " + e, "error");
      }
    }
  });
}

async function loadSecurityLogs(isManual = false) {
  const btn = document.getElementById('btn-refresh-audit');
  if (btn) btn.querySelector('.refresh-icon')?.classList.add('spinning');
  try {
    const res = await fetch('/api/auth/security-logs', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    const logs = await res.json();
    const tbody = document.getElementById('audit-log-rows');
    if (!logs || logs.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No security events recorded yet.</td></tr>';
      return;
    }
    tbody.innerHTML = logs.map(l => `
      <tr>
        <td><span class="badge ${l.event_type.includes('SUCCESS') || l.event_type.includes('INIT') ? 'badge-fb' : 'badge-yt'}">${l.event_type}</span></td>
        <td style="font-weight:600;">${l.username || 'System'}</td>
        <td style="font-family:monospace;font-size:11px;">${l.ip_address || '127.0.0.1'}</td>
        <td style="font-size:12px;color:var(--text-muted);">${l.details || ''}</td>
        <td style="font-size:11px;color:var(--text-muted);font-family:monospace;">${(l.timestamp || '').replace('T', ' ').slice(0, 19)}</td>
      </tr>
    `).join('');
    if (isManual) showToast("Security audit logs refreshed! 📜", "success", 1500);
  } catch (e) {
    if (isManual) showToast("Failed to refresh security logs: " + e, "error");
  } finally {
    if (btn) {
      setTimeout(() => btn.querySelector('.refresh-icon')?.classList.remove('spinning'), 400);
    }
  }
}


// ── KEY VAULT MANAGEMENT ────────────────────────────────────────────────────

async function loadVaultKeys() {
  try {
    const res = await fetch('/api/vault', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    if (res.status === 200) {
      const keys = await res.json();
      if (keys.gemini_api_key) document.getElementById('cfg-gemini').value = keys.gemini_api_key;
      if (keys.gemini_model) document.getElementById('cfg-gemini-model').value = keys.gemini_model;
      if (keys.pexels_api_key) document.getElementById('cfg-pexels').value = keys.pexels_api_key;
      if (keys.youtube_channel_url) document.getElementById('cfg-youtube-url').value = keys.youtube_channel_url;
      if (keys.facebook_page_access_token) document.getElementById('cfg-fb-token').value = keys.facebook_page_access_token;
      if (keys.facebook_page_id) document.getElementById('cfg-fb-id').value = keys.facebook_page_id;
      if (keys.tiktok_access_token) document.getElementById('cfg-tt-token').value = keys.tiktok_access_token;
    }
  } catch (e) {}
}

async function saveVaultKeys() {
  if (isGenerationInProgress) {
    showToast("Cannot modify API vault keys while video generation is running.", "warning");
    return;
  }
  const gemini = document.getElementById('cfg-gemini').value;
  const model = document.getElementById('cfg-gemini-model').value;
  const pexels = document.getElementById('cfg-pexels').value;
  const youtubeUrl = document.getElementById('cfg-youtube-url').value;
  const youtubeSecret = document.getElementById('cfg-youtube-secret').value;
  const fbToken = document.getElementById('cfg-fb-token').value;
  const fbId = document.getElementById('cfg-fb-id').value;
  const ttToken = document.getElementById('cfg-tt-token').value;

  try {
    const res = await fetch('/api/vault/save', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      },
      body: JSON.stringify({ 
        gemini, 
        model, 
        pexels, 
        youtube_url: youtubeUrl,
        youtube_secret: youtubeSecret,
        fb_token: fbToken, 
        fb_id: fbId, 
        tt_token: ttToken 
      })
    });
    const d = await res.json();
    showToast(d.message, "success");
    runHealthCheck();
  } catch (e) {
    showToast("Could not save vault: " + e, "error");
  }
}


// ── CYBER MODAL & TOAST ENGINE ──────────────────────────────────────────────

function showCyberModal({ icon, title, subtitle, summaryItems, confirmText, confirmStyle, onConfirm }) {
  document.getElementById('modal-badge').innerText = icon || '⚡';
  document.getElementById('modal-title').innerText = title || 'Confirm Action';
  document.getElementById('modal-subtitle').innerText = subtitle || '';
  
  const summaryBox = document.getElementById('modal-summary');
  if (summaryItems && summaryItems.length > 0) {
    summaryBox.style.display = 'block';
    summaryBox.innerHTML = summaryItems.map(item => `
      <div class="modal-summary-item">
        <span class="modal-summary-label">${item.label}</span>
        <span class="modal-summary-val">${item.value}</span>
      </div>
    `).join('');
  } else {
    summaryBox.style.display = 'none';
  }

  const btnConfirm = document.getElementById('modal-btn-confirm');
  btnConfirm.innerText = confirmText || 'Confirm';
  if (confirmStyle) {
    btnConfirm.style.background = confirmStyle;
  } else {
    btnConfirm.style.background = 'linear-gradient(135deg, #ff3366, #e6004c)';
  }

  currentModalCallback = onConfirm;
  btnConfirm.onclick = () => {
    const cb = currentModalCallback;
    closeCyberModal();
    if (typeof cb === 'function') {
      cb();
    }
  };

  document.getElementById('cyber-modal').classList.add('active');
}

function closeCyberModal() {
  document.getElementById('cyber-modal').classList.remove('active');
  currentModalCallback = null;
}

function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  const icon = type === 'success' ? '●' : type === 'error' ? '●' : type === 'warning' ? '●' : '●';
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icon}</span><span style="flex:1;">${message}</span>`;
  toast.onclick = () => toast.remove();
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px) scale(0.95)';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}



function confirmCancelGeneration() {
  showCyberModal({
    icon: '⏹️',
    title: 'Cancel Active Generation?',
    subtitle: 'This will immediately abort the video generation pipeline and halt all remaining videos in the current batch.',
    confirmText: 'Stop Generation Batch',
    confirmStyle: 'linear-gradient(135deg, #ef4444, #b91c1c)',
    onConfirm: async () => {
      try {
        const res = await fetch('/api/generate/cancel', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + currentSessionToken
          }
        });
        const data = await res.json();
        showToast(data.message || "Generation cancelled.", "warning");
        setGlobalBusyState(false);
        pollProgress();
      } catch(e) {
        showToast("Error cancelling generation: " + e, "error");
      }
    }
  });
}

function confirmSaveWeeklySchedule() {
  showCyberModal({
    icon: '📅',
    title: 'Save 7-Day Weekly Schedule?',
    subtitle: 'This will update your automated daily publishing slots and sync with the background autopilot daemon.',
    confirmText: 'Save Schedule',
    confirmStyle: 'var(--brand-gradient)',
    onConfirm: saveWeeklySchedule
  });
}

function confirmToggleDaemon() {
  const isCurrentlyActive = document.getElementById('btn-toggle-daemon')?.innerText?.includes('Active');
  showCyberModal({
    icon: isCurrentlyActive ? '⏸️' : '▶️',
    title: isCurrentlyActive ? 'Pause Autopilot Daemon?' : 'Activate Autopilot Daemon?',
    subtitle: isCurrentlyActive ? 'Automated scheduled daily posting will be temporarily paused.' : 'The autopilot daemon will actively monitor your weekly time slots and post automatically.',
    confirmText: isCurrentlyActive ? 'Pause Autopilot' : 'Activate Autopilot',
    confirmStyle: isCurrentlyActive ? 'linear-gradient(135deg, #f59e0b, #d97706)' : 'linear-gradient(135deg, #10b981, #059669)',
    onConfirm: toggleSchedulerDaemon
  });
}

function confirmDeployNextQueueVideo() {
  showCyberModal({
    icon: '🚀',
    title: 'Deploy Next Queued Video?',
    subtitle: 'The next pending video in your daily schedule will be immediately published to YouTube, Facebook, and TikTok.',
    confirmText: 'Deploy Video Now',
    confirmStyle: 'linear-gradient(135deg, #10b981, #059669)',
    onConfirm: deployNextQueueVideo
  });
}

function confirmSaveVaultKeys() {
  showCyberModal({
    icon: '🔐',
    title: 'Encrypt & Save Key Vault?',
    subtitle: 'Your API keys and credentials will be encrypted with AES PBKDF2 into the secure database.',
    confirmText: 'Save Encrypted Keys',
    confirmStyle: 'var(--brand-gradient)',
    onConfirm: saveVaultKeys
  });
}

function confirmCreateUser(e) {
  e.preventDefault();
  const uname = document.getElementById('new-user-name').value.trim();
  const email = document.getElementById('new-user-email').value.trim();
  
  if (!uname) {
    showToast("Please enter a username", "warning");
    return;
  }
  
  showCyberModal({
    icon: '👤',
    title: 'Create Operator Account?',
    subtitle: 'A new user account with dedicated vault access will be registered in the system.',
    summaryItems: [
      { label: 'Username', value: uname },
      { label: 'Email', value: email || 'None' },
      { label: 'Role', value: 'Operator' }
    ],
    confirmText: 'Create Account',
    confirmStyle: 'var(--brand-gradient)',
    onConfirm: () => handleCreateUser(e)
  });
}

function confirmLogoutUser() {
  showCyberModal({
    icon: '🚪',
    title: 'Sign Out of Studio?',
    subtitle: 'Your active session will be cleared from this browser. You can sign back in at any time.',
    confirmText: 'Sign Out',
    confirmStyle: 'linear-gradient(135deg, #ef4444, #b91c1c)',
    onConfirm: logoutUser
  });
}

// ── STUDIO & TAB HANDLERS ───────────────────────────────────────────────────

function switchTab(name) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector(`button[onclick="switchTab('${name}')"]`).classList.add('active');
  document.getElementById(`tab-${name}`).classList.add('active');

  if (name === 'analytics') loadAnalyticsData();
  if (name === 'scheduler') { loadWeeklySchedule(); loadScheduledQueue(); }
  if (name === 'apis') { loadVaultKeys(); runHealthCheck(); }
  if (name === 'security') { loadUsersList(); loadSecurityLogs(); }
  if (name === 'storage') loadStorageData();
}

function onVideoCountChange(val) {
  let num = parseInt(val) || 1;
  if (num < 1) num = 1;
  if (num > 100) num = 100;
  
  const pillDisplay = document.getElementById('pill-count-display');
  if (pillDisplay) {
    pillDisplay.innerText = num === 1 ? '1 Video' : `${num} Videos`;
  }
  
  // Highlight matching quick pill if any
  document.querySelectorAll('.count-pill-btn').forEach(btn => {
    const btnVal = parseInt(btn.innerText);
    if (btnVal === num) {
      btn.classList.add('active');
    } else {
      btn.classList.remove('active');
    }
  });

  // Calculate ~50 token budget display
  const tokenBudget = num * 50;
  const costEst = (tokenBudget * 0.0000002).toFixed(5);
  const budgetText = document.getElementById('token-budget-text');
  if (budgetText) {
    if (num === 1) {
      budgetText.innerText = `Flow Budget: ~50 tokens ($0.00001) for 1 video`;
    } else {
      budgetText.innerText = `Flow Budget: ~${tokenBudget.toLocaleString()} tokens ($${costEst}) for ${num} videos (~50/vid)`;
    }
  }

  validateStudioForm();
}

function selectQuickCount(n) {
  const input = document.getElementById('video-count');
  if (input) {
    input.value = n;
    onVideoCountChange(n);
  }
}

async function loadScheduledQueue(isManual = false) {
  const btn = document.getElementById('btn-refresh-queue');
  if (isManual && btn) {
    btn.querySelector('.refresh-icon')?.classList.add('spinning');
  }
  try {
    const res = await fetch('/api/queue', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    if (res.status === 200) {
      const data = await res.json();
      const total = data.total_queued || 0;
      const pending = data.pending || 0;
      const deployed = data.deployed || 0;
      const items = data.items || [];

      const badge = document.getElementById('queue-count-badge');
      if (badge) badge.innerText = `${pending} Pending / ${total} Total`;
      if (document.getElementById('queue-stat-total')) document.getElementById('queue-stat-total').innerText = total;
      if (document.getElementById('queue-stat-pending')) document.getElementById('queue-stat-pending').innerText = pending;
      if (document.getElementById('queue-stat-deployed')) document.getElementById('queue-stat-deployed').innerText = deployed;

      const tbody = document.getElementById('queue-table-body');
      if (!tbody) return;

      if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:24px;">No videos currently queued. Check "Auto-Enroll in Daily Schedule" in the Studio to schedule a 40-video batch!</td></tr>`;
      } else {
        tbody.innerHTML = items.map((item, idx) => {
          const isDep = item.status === 'deployed';
          const isErr = item.status === 'error';
          const statusBadge = isDep ? '<span class="status-pill status-success">✅ Deployed</span>' : (isErr ? '<span class="status-pill status-failed">❌ Error</span>' : '<span class="status-pill status-pending">⏳ Scheduled</span>');
          const slotName = item.deployment_slot || `Day ${idx + 1}`;
          const dateStr = item.deployed_at ? `Posted: ${item.deployed_at.slice(0,16).replace('T',' ')}` : (item.created_at || '').slice(0,10);
          return `
            <tr>
              <td style="font-weight:700;color:var(--accent-cyan);">${slotName}</td>
              <td style="font-weight:600;max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${item.title || 'Untitled'}</td>
              <td style="font-size:11px;color:var(--text-muted);max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${item.master_prompt || '-'}</td>
              <td><span class="badge badge-dry">${item.art_style || 'Auto'}</span></td>
              <td>${item.duration || 60}s</td>
              <td>${statusBadge}</td>
              <td style="font-size:11px;color:var(--text-muted);font-family:monospace;">${dateStr}</td>
            </tr>
          `;
        }).join('');
      }

      if (isManual) showToast("Daily deployment queue refreshed! 📦", "success", 1500);
    }
  } catch (e) {
    if (isManual) showToast("Failed to refresh queue: " + e, "error");
  } finally {
    if (btn) {
      setTimeout(() => btn.querySelector('.refresh-icon')?.classList.remove('spinning'), 400);
    }
  }
}

async function deployNextQueueVideo() {
  if (isGenerationInProgress) {
    showToast("A generation process is already running.", "warning");
    return;
  }
  showToast("Deploying next queued video...", "info");
  try {
    const res = await fetch('/api/queue/deploy-next', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      }
    });
    const data = await res.json();
    if (data.status === 'success' || data.id) {
      showToast(`Deployed: '${data.title || 'Video'}'! 🚀`, "success");
      loadScheduledQueue(false);
    } else {
      showToast(data.message || "No pending videos to deploy.", "info");
    }
  } catch (e) {
    showToast("Error deploying queued video: " + e, "error");
  }
}

function confirmClearQueue() {
  showCyberModal({
    icon: '🗑️',
    title: 'Clear Daily Deployment Queue?',
    subtitle: 'This will remove all pending queued videos from automated daily scheduling.',
    confirmText: 'Clear Queue',
    confirmStyle: 'linear-gradient(135deg, #ff3366, #e6004c)',
    onConfirm: async () => {
      try {
        const res = await fetch('/api/queue/clear', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + currentSessionToken
          }
        });
        const data = await res.json();
        showToast("Scheduled deployment queue cleared!", "info");
        loadScheduledQueue(false);
      } catch (e) {
        showToast("Error clearing queue: " + e, "error");
      }
    }
  });
}

// ── EXPANDED ART STYLES & SEARCHABLE DROPDOWN ENGINE ───────────────────────

const ALL_ART_STYLES = [
  { id: 'auto', name: 'Auto-Rotate (Recommended)', icon: '🔄', badge: 'Cycles 60 Vids', desc: 'Automatically cycles through distinct aesthetic styles every 60 videos', keywords: 'auto rotate recommend cycle default all' },
  { id: 'dark_fantasy', name: 'Dark Fantasy & Horror', icon: '💀', badge: 'Horror / Myth', desc: 'Moody, dark, supernatural folklore, aswang & cursed places', keywords: 'horror scary dark folklore myth aswang curse spooky' },
  { id: 'cinematic_doc', name: 'Cinematic Documentary', icon: '🎥', badge: 'Documentary', desc: 'Clean, authoritative, National Geographic documentary aesthetic', keywords: 'doc documentary clean facts discovery science real history' },
  { id: 'lofi_aesthetic', name: 'Lofi Aesthetic', icon: '☕', badge: 'Chill / Cozy', desc: 'Warm, cozy, nostalgic vintage analog film look & soothing vibes', keywords: 'lofi chill cozy warm nostalgic aesthetic soft relax' },
  { id: 'neon_cyberpunk', name: 'Neon Cyberpunk', icon: '⚡', badge: 'Sci-Fi / Tech', desc: 'Electric, vibrant, futuristic high-tech neon energy', keywords: 'neon cyberpunk tech future ai electric vibrant sci-fi' },
  { id: 'nature_epic', name: 'Nature Epic', icon: '🌿', badge: 'Wildlife / Nature', desc: 'Breathtaking wildlife, ocean depths, Planet Earth quality', keywords: 'nature wildlife ocean animals earth landscape aerial' },
  { id: 'true_crime_mystery', name: 'True Crime & Mystery', icon: '🔍', badge: 'Investigation', desc: 'Grainy, suspenseful, dark investigative noir & unsolved cases', keywords: 'crime mystery investigation noir dark secrets unsolved evidence' },
  { id: 'epic_adventure', name: 'Epic Adventure', icon: '⚔️', badge: 'Cinematic Movie', desc: 'Wide shots, dramatic, awe-inspiring movie trailer energy', keywords: 'epic adventure action movie cinematic trailer gods battles' },
  { id: 'hustle_motivation', name: 'Hustle & Motivation', icon: '💎', badge: 'Wealth / Mindset', desc: 'Bold, luxury, aspirational self-improvement mindset', keywords: 'hustle motivation money success wealth luxury mindset business' },
  { id: 'asmr_satisfying', name: 'Satisfying & ASMR Macro', icon: '🧼', badge: 'Macro / ASMR', desc: 'Ultra-crisp macro textures, hypnotic kinetics & clean physics', keywords: 'asmr satisfying macro soap kinetic slow motion relax textures physics' },
  { id: 'vintage_retro', name: '80s Retro VHS / Synthwave', icon: '📼', badge: 'Retro 80s', desc: 'Analog VHS tape, scanlines & warm sunset glow', keywords: 'retro 80s vhs synthwave vintage nostalgia analog sunset tape' },
  { id: 'minimalist_modern', name: 'Minimalist Clean Studio', icon: '⚪', badge: 'Studio / Minimal', desc: 'High-key studio lighting & sleek Apple-like design', keywords: 'minimalist clean studio modern sleek white high-key apple' },
  { id: 'deep_space_cosmos', name: 'Cosmic Sci-Fi & Universe', icon: '🌌', badge: 'Space / Cosmos', desc: 'Nebula colors, starry deep space awe & universe mysteries', keywords: 'space cosmos universe galaxy nebula stars planets black hole' },
  { id: 'dark_academia_history', name: 'Dark Academia & History', icon: '📜', badge: 'Ancient History', desc: 'Antique parchment, moody library & classical sculptures', keywords: 'dark academia history philosophy classical antique library greek lore' },
  { id: 'anime_vibrant', name: 'Vibrant Anime & Action', icon: '💥', badge: 'Dynamic Pop', desc: 'Pop colors, dynamic motion & high-octane comic energy', keywords: 'anime vibrant action comic pop colorful dynamic high energy battle' }
];

function initArtStyles() {
  const hiddenSelect = document.getElementById('art-style');
  const optionsList = document.getElementById('art-style-options-list');
  if (!hiddenSelect || !optionsList) return;

  // Populate hidden select options
  hiddenSelect.innerHTML = ALL_ART_STYLES.map(s => `
    <option value="${s.id}" ${s.id === 'auto' ? 'selected' : ''}>${s.name}</option>
  `).join('');

  renderArtStyleOptions(ALL_ART_STYLES, 'auto');

  // Close when clicking outside
  document.addEventListener('click', (e) => {
    const trigger = document.getElementById('art-style-trigger');
    const popup = document.getElementById('art-style-popup');
    if (!trigger || !popup) return;
    if (!trigger.contains(e.target) && !popup.contains(e.target)) {
      closeArtStyleDropdown();
    }
  });
}

function renderArtStyleOptions(styles, selectedId) {
  const optionsList = document.getElementById('art-style-options-list');
  if (!optionsList) return;

  if (styles.length === 0) {
    optionsList.innerHTML = `
      <div style="padding:16px 12px;text-align:center;color:var(--text-muted);font-size:12px;">
        🔍 No matching art styles found
      </div>
    `;
    return;
  }

  optionsList.innerHTML = styles.map(s => {
    const isSelected = (s.id === selectedId);
    return `
      <div class="style-option-item ${isSelected ? 'selected' : ''}" onclick="selectArtStyle('${s.id}')" role="option" aria-selected="${isSelected}">
        <span class="style-opt-icon">${s.icon}</span>
        <div class="style-opt-info">
          <div class="style-opt-header">
            <span class="style-opt-title">${s.name}</span>
            <span class="style-opt-badge">${s.badge}</span>
          </div>
          <div class="style-opt-desc">${s.desc}</div>
        </div>
      </div>
    `;
  }).join('');
}

function toggleArtStyleDropdown(e) {
  if (e) e.stopPropagation();
  if (isGenerationInProgress) return;

  const trigger = document.getElementById('art-style-trigger');
  const popup = document.getElementById('art-style-popup');
  const chevron = document.getElementById('art-style-chevron');
  const searchInput = document.getElementById('art-style-search');

  const isOpen = popup.classList.contains('open');
  if (isOpen) {
    closeArtStyleDropdown();
  } else {
    popup.classList.add('open');
    trigger.classList.add('active');
    trigger.setAttribute('aria-expanded', 'true');
    if (chevron) chevron.style.transform = 'rotate(180deg)';
    if (searchInput) {
      searchInput.value = '';
      const currentSelected = document.getElementById('art-style')?.value || 'auto';
      renderArtStyleOptions(ALL_ART_STYLES, currentSelected);
      setTimeout(() => searchInput.focus(), 50);
    }
  }
}

function closeArtStyleDropdown() {
  const trigger = document.getElementById('art-style-trigger');
  const popup = document.getElementById('art-style-popup');
  const chevron = document.getElementById('art-style-chevron');
  if (popup) popup.classList.remove('open');
  if (trigger) {
    trigger.classList.remove('active');
    trigger.setAttribute('aria-expanded', 'false');
  }
  if (chevron) chevron.style.transform = 'rotate(0deg)';
}

function filterArtStyles(query) {
  const q = (query || '').toLowerCase().trim();
  const currentSelected = document.getElementById('art-style')?.value || 'auto';
  if (!q) {
    renderArtStyleOptions(ALL_ART_STYLES, currentSelected);
    return;
  }
  const filtered = ALL_ART_STYLES.filter(s => 
    s.name.toLowerCase().includes(q) ||
    s.desc.toLowerCase().includes(q) ||
    s.badge.toLowerCase().includes(q) ||
    (s.keywords && s.keywords.toLowerCase().includes(q))
  );
  renderArtStyleOptions(filtered, currentSelected);
}

function selectArtStyle(styleId) {
  const style = ALL_ART_STYLES.find(s => s.id === styleId) || ALL_ART_STYLES[0];
  const hiddenSelect = document.getElementById('art-style');
  if (hiddenSelect) {
    hiddenSelect.value = style.id;
  }

  const iconElem = document.getElementById('art-style-selected-icon');
  const nameElem = document.getElementById('art-style-selected-name');
  const badgeElem = document.getElementById('art-style-selected-badge');

  if (iconElem) iconElem.innerText = style.icon;
  if (nameElem) nameElem.innerText = style.name;
  if (badgeElem) badgeElem.innerText = `(${style.badge})`;

  closeArtStyleDropdown();
  validateStudioForm();
  showToast(`Art style selected: ${style.name} ${style.icon}`, "info", 1800);
}

let isGenerationInProgress = false;

function setGlobalBusyState(isBusy) {
  isGenerationInProgress = Boolean(isBusy);

  // Studio Form Inputs & Chips
  const promptInput = document.getElementById('prompt-input');
  const countSelect = document.getElementById('video-count');
  const durSelect = document.getElementById('video-duration');
  const styleSelect = document.getElementById('art-style');
  const artTrigger = document.getElementById('art-style-trigger');
  const chips = document.querySelectorAll('.chips .chip');

  if (promptInput) promptInput.disabled = isBusy;
  if (countSelect) countSelect.disabled = isBusy;
  if (durSelect) durSelect.disabled = isBusy;
  if (styleSelect) styleSelect.disabled = isBusy;
  if (artTrigger) {
    if (isBusy) {
      artTrigger.classList.add('disabled');
      closeArtStyleDropdown();
    } else {
      artTrigger.classList.remove('disabled');
    }
  }
  chips.forEach(c => {
    c.disabled = isBusy;
    if (isBusy) c.classList.add('chip-disabled');
    else c.classList.remove('chip-disabled');
  });

  // Studio Action Buttons & Validation Hint
  const btnGen = document.getElementById('btn-generate');
  const btnDry = document.getElementById('btn-dryrun');
  const btnCancel = document.getElementById('btn-cancel');
  const btnCancelMon = document.getElementById('btn-cancel-monitor');
  const hint = document.getElementById('studio-validation-hint');

  if (isBusy) {
    if (btnGen) {
      btnGen.style.display = 'none';
    }
    if (btnDry) {
      btnDry.style.display = 'none';
    }
    if (btnCancel) {
      btnCancel.style.display = 'flex';
    }
    if (btnCancelMon) {
      btnCancelMon.style.display = 'inline-flex';
    }
    if (hint) {
      hint.innerHTML = '<span style="color:var(--accent-cyan);font-weight:700;">Generation pipeline running... Click "Cancel Current Generation" below to abort at any time.</span>';
      hint.style.borderColor = 'rgba(56, 189, 248, 0.35)';
      hint.style.background = 'rgba(56, 189, 248, 0.06)';
    }
  } else {
    if (btnGen) {
      btnGen.style.display = 'flex';
    }
    if (btnDry) {
      btnDry.style.display = 'flex';
    }
    if (btnCancel) {
      btnCancel.style.display = 'none';
    }
    if (btnCancelMon) {
      btnCancelMon.style.display = 'none';
    }
    validateStudioForm();
  }

  // Storage Tab Controls
  const btnClean = document.getElementById('btn-clean-storage');
  if (btnClean) {
    btnClean.disabled = isBusy;
    if (isBusy) btnClean.classList.add('btn-disabled');
    else btnClean.classList.remove('btn-disabled');
  }

  // Scheduler Tab Controls
  const btnRunToday = document.getElementById('btn-run-today');
  const btnSaveSched = document.getElementById('btn-save-sched');
  const btnSaveSchedBottom = document.getElementById('btn-save-sched-bottom');
  const btnToggleDaemon = document.getElementById('btn-toggle-daemon');
  if (btnRunToday) btnRunToday.disabled = isBusy;
  if (btnSaveSched) btnSaveSched.disabled = isBusy;
  if (btnSaveSchedBottom) btnSaveSchedBottom.disabled = isBusy;
  if (btnToggleDaemon) btnToggleDaemon.disabled = isBusy;

  document.querySelectorAll('#weekly-days-container input, #weekly-days-container select').forEach(el => {
    el.disabled = isBusy;
  });

  // Vault Tab Controls
  const btnVaultSave = document.getElementById('btn-vault-save');
  const btnHealthCheck = document.getElementById('btn-health-check');
  if (btnVaultSave) btnVaultSave.disabled = isBusy;
  if (btnHealthCheck) btnHealthCheck.disabled = isBusy;
}

function setPrompt(text) {
  if (isGenerationInProgress) {
    showToast("Generation is currently running. Please wait for completion.", "warning");
    return;
  }
  const elem = document.getElementById('prompt-input');
  if (elem) {
    elem.value = text;
    validateStudioForm();
    showToast("Prompt loaded! Buttons unlocked ✨", "info", 2000);
  }
}

function validateStudioForm() {
  if (isGenerationInProgress) return false;

  const prompt = (document.getElementById('prompt-input')?.value || '').trim();
  const count = document.getElementById('video-count')?.value || '';
  const duration = document.getElementById('video-duration')?.value || '';
  const style = document.getElementById('art-style')?.value || '';

  const isValid = (prompt.length > 0) && (count !== '') && (duration !== '') && (style !== '');

  const btnGen = document.getElementById('btn-generate');
  const btnDry = document.getElementById('btn-dryrun');
  const hint = document.getElementById('studio-validation-hint');

  if (btnGen && btnDry) {
    if (isValid) {
      btnGen.disabled = false;
      btnDry.disabled = false;
      btnGen.classList.remove('btn-disabled');
      btnDry.classList.remove('btn-disabled');
      if (hint) {
        hint.innerHTML = '✨ <span style="color:var(--accent-green);font-weight:700;">All 4 required fields filled! Ready to launch or test run.</span>';
        hint.style.borderColor = 'rgba(0, 240, 144, 0.35)';
        hint.style.background = 'rgba(0, 240, 144, 0.06)';
      }
    } else {
      btnGen.disabled = true;
      btnDry.disabled = true;
      btnGen.classList.add('btn-disabled');
      btnDry.classList.add('btn-disabled');
      if (hint) {
        hint.innerHTML = '<span style="color:var(--accent-amber);">Enter a topic prompt above to unlock Generation & Dry Run buttons.</span>';
        hint.style.borderColor = '#1c1f32';
        hint.style.background = '#090a10';
      }
    }
  }
  return isValid;
}

function handleGenerateClick(dryRun) {
  if (isGenerationInProgress) {
    showToast("A video generation batch is currently running. Please wait for completion.", "warning");
    return;
  }
  if (!validateStudioForm()) {
    showToast("Please enter a topic prompt and verify all 4 required fields (*) first!", "warning");
    document.getElementById('prompt-input')?.focus();
    return;
  }
  confirmGeneration(dryRun);
}

function confirmGeneration(dryRun) {
  if (isGenerationInProgress) return;
  const prompt = (document.getElementById('prompt-input')?.value || '').trim();
  const count = parseInt(document.getElementById('video-count')?.value) || 1;
  const duration = parseInt(document.getElementById('video-duration')?.value) || 60;
  const styleSelect = document.getElementById('art-style');
  const styleName = styleSelect ? styleSelect.options[styleSelect.selectedIndex]?.text : 'Auto';
  const artStyle = styleSelect ? styleSelect.value : 'auto';
  const autoQueue = document.getElementById('cfg-auto-queue')?.checked || false;

  const topicSummary = prompt.length > 38 ? prompt.slice(0, 38) + '...' : prompt;

  if (dryRun) {
    showCyberModal({
      icon: '🧪',
      title: 'Run Test Pipeline (Dry Run)',
      subtitle: 'Render video locally to verify script, neural voiceover, visual pacing & captions without uploading.',
      summaryItems: [
        { label: 'Topic / Niche', value: topicSummary },
        { label: 'Batch Count', value: `${count} Video(s)` },
        { label: 'Duration', value: `${duration} Seconds` },
        { label: 'Visual Style', value: styleName },
        { label: 'Daily Auto-Schedule', value: autoQueue ? 'Yes (Enrolled into Daily Queue)' : 'No (Instant Only)' },
        { label: 'Upload Mode', value: 'Local Only (No Uploads)' }
      ],
      confirmText: 'Start Test Run',
      confirmStyle: 'linear-gradient(135deg, #00f090, #00b86b)',
      onConfirm: () => startGeneration(true)
    });
  } else {
    showCyberModal({
      icon: '🚀',
      title: 'Launch Video Generation & Auto-Post',
      subtitle: 'The system will generate high-retention faceless videos and auto-publish them.',
      summaryItems: [
        { label: 'Topic / Niche', value: topicSummary },
        { label: 'Batch Count', value: `${count} Video(s)` },
        { label: 'Duration', value: `${duration} Seconds` },
        { label: 'Visual Style', value: styleName },
        { label: 'Daily Auto-Schedule', value: autoQueue ? 'Yes (Enrolled into Daily Queue)' : 'No (Instant Post)' },
        { label: 'Platforms', value: 'YouTube, Facebook & TikTok' },
        { label: 'Anti-AI Protection', value: 'Active (Metadata Scrubbed)' },
        { label: 'Zero-Storage', value: 'Auto-Cleanup on Upload' }
      ],
      confirmText: 'Launch & Auto-Post',
      confirmStyle: 'linear-gradient(135deg, #ff3366, #e6004c)',
      onConfirm: () => startGeneration(false)
    });
  }
}

async function startGeneration(dryRun) {
  if (isGenerationInProgress) {
    showToast("A video generation batch is already in progress!", "warning");
    return;
  }
  const prompt = (document.getElementById('prompt-input')?.value || '').trim();
  const count = parseInt(document.getElementById('video-count')?.value) || 1;
  const duration = parseInt(document.getElementById('video-duration')?.value) || 60;
  const art_style = document.getElementById('art-style')?.value || 'auto';
  const auto_queue = document.getElementById('cfg-auto-queue')?.checked || false;

  setGlobalBusyState(true);
  showToast(dryRun ? "Starting Test Run..." : "Starting Generation...", "info");

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      },
      body: JSON.stringify({ prompt, count, duration, art_style, dry_run: dryRun, auto_queue })
    });
    const data = await res.json();
    if (data.status === 'started') {
      showToast("Pipeline initiated! Streaming live console...", "success");
      pollProgress();
    } else {
      showToast(data.message || "Could not start generation", "warning");
      setGlobalBusyState(false);
    }
  } catch (e) {
    showToast("Error starting generation: " + e, "error");
    setGlobalBusyState(false);
  }
}

function formatConsoleLogEntry(log) {
  if (!log) return '';
  let color = '#b4bccf';
  let badgeIcon = 'ℹ️';
  const lower = log.toLowerCase();

  if (lower.includes('error') || lower.includes('failed') || lower.includes('fatal')) {
    color = '#ff4d6d';
    badgeIcon = '❌';
  } else if (lower.includes('success') || lower.includes('finished') || lower.includes('complete') || lower.includes('saved')) {
    color = '#00f090';
    badgeIcon = '✅';
  } else if (lower.includes('step 1') || lower.includes('[script]')) {
    color = '#38bdf8';
    badgeIcon = '⚡';
  } else if (lower.includes('step 2') || lower.includes('[voiceover]')) {
    color = '#fbbf24';
    badgeIcon = '🎙️';
  } else if (lower.includes('step 3') || lower.includes('[stock hd]')) {
    color = '#c084fc';
    badgeIcon = '📥';
  } else if (lower.includes('step 4') || lower.includes('[render') || lower.includes('[thumbnail]')) {
    color = '#f472b6';
    badgeIcon = '🎨';
  } else if (lower.includes('step 5') || lower.includes('[anti-ai]')) {
    color = '#34d399';
    badgeIcon = '🛡️';
  } else if (lower.includes('step 6') || lower.includes('auto-posting') || lower.includes('youtube') || lower.includes('facebook') || lower.includes('tiktok')) {
    color = '#60a5fa';
    badgeIcon = '🚀';
  } else if (lower.includes('starting') || lower.includes('initializing')) {
    color = '#38bdf8';
    badgeIcon = '🎬';
  }

  return `<div class="log-entry" style="color:${color};"><span style="margin-right:6px;opacity:0.85;">${badgeIcon}</span>${log}</div>`;
}

function updatePipelineMonitor(data) {
  if (!data) return;
  const isRunning = Boolean(data.is_running);
  const percent = Math.min(100, Math.max(0, data.progress_percent || 0));
  const title = data.step_title || (isRunning ? "Processing Pipeline..." : "Pipeline Idle");
  const desc = data.step_desc || (isRunning ? "Executing automated generation..." : "Waiting for prompt generation trigger... Enter a prompt and click Generate!");
  const elapsed = data.elapsed_seconds || 0;
  const remaining = data.remaining_seconds != null ? data.remaining_seconds : 0;

  const mins = String(Math.floor(elapsed / 60)).padStart(2, '0');
  const secs = String(elapsed % 60).padStart(2, '0');

  const titleElem = document.getElementById('pipeline-title');
  const descElem = document.getElementById('pipeline-desc');
  const percentElem = document.getElementById('pipeline-percent-badge');
  const timerElem = document.getElementById('pipeline-timer');
  const countdownElem = document.getElementById('pipeline-countdown');
  const barElem = document.getElementById('pipeline-progress-bar');
  const beaconElem = document.getElementById('pipeline-beacon');

  if (titleElem) titleElem.innerText = title;
  if (descElem) descElem.innerText = desc;
  if (percentElem) percentElem.innerText = `${percent}%`;
  if (timerElem) timerElem.innerText = `⏱️ ${mins}:${secs}`;

  if (countdownElem) {
    if (isRunning) {
      if (remaining > 60) {
        const remM = Math.floor(remaining / 60);
        const remS = remaining % 60;
        countdownElem.innerHTML = `⏳ ETA: ~${remM}m ${remS}s left`;
      } else if (remaining > 0) {
        countdownElem.innerHTML = `⏳ ETA: ~${remaining}s left`;
      } else {
        countdownElem.innerHTML = `⏳ ETA: Finalizing...`;
      }
      countdownElem.style.borderColor = 'rgba(56, 189, 248, 0.4)';
      countdownElem.style.color = 'var(--accent-cyan)';
      countdownElem.style.background = 'rgba(56, 189, 248, 0.12)';
    } else if (percent === 100) {
      countdownElem.innerHTML = `🎉 Finished in ${mins}:${secs}`;
      countdownElem.style.borderColor = 'rgba(0, 240, 144, 0.4)';
      countdownElem.style.color = 'var(--accent-green)';
      countdownElem.style.background = 'rgba(0, 240, 144, 0.12)';
    } else {
      countdownElem.innerHTML = `ETA: Idle`;
      countdownElem.style.borderColor = '#29304c';
      countdownElem.style.color = 'var(--text-muted)';
      countdownElem.style.background = '#191c2c';
    }
  }

  if (barElem) barElem.style.width = `${percent}%`;

  if (beaconElem) {
    if (isRunning) {
      beaconElem.className = 'beacon-active';
    } else if (percent === 100) {
      beaconElem.className = 'beacon-complete';
    } else {
      beaconElem.className = 'beacon-idle';
    }
  }

  const stages = data.stages || [
    { id: 1, name: "Script Writing", icon: "⚡", status: "pending" },
    { id: 2, name: "Voiceover", icon: "🎙️", status: "pending" },
    { id: 3, name: "Stock Footage", icon: "📥", status: "pending" },
    { id: 4, name: "Assembly & Captions", icon: "🎨", status: "pending" },
    { id: 5, name: "Anti-AI Scrub", icon: "🛡️", status: "pending" },
    { id: 6, name: "Distribution", icon: "🚀", status: "pending" }
  ];

  const gridElem = document.getElementById('pipeline-stages-grid');
  if (gridElem) {
    gridElem.innerHTML = stages.map(s => {
      let icon = s.status === 'completed' ? '✅' : (s.status === 'active' ? '🔄' : (s.icon || '●'));
      let badgeLabel = s.status === 'completed' ? 'Done' : (s.status === 'active' ? 'Running' : 'Pending');
      return `
        <div class="stage-pill ${s.status}">
          <span style="font-size:13px;">${icon}</span>
          <div style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
            <div style="font-weight:700;font-size:11px;">${s.name}</div>
            <div style="font-size:9px;opacity:0.8;text-transform:uppercase;">${badgeLabel}</div>
          </div>
        </div>
      `;
    }).join('');
  }
}

let pollTimer = null;
function pollProgress() {
  if (pollTimer) clearInterval(pollTimer);

  const checkStatus = async () => {
    try {
      const res = await fetch('/api/status', {
        headers: { 'Authorization': 'Bearer ' + currentSessionToken }
      });
      if (res.status !== 200) return;
      const data = await res.json();

      updatePipelineMonitor(data);
      setGlobalBusyState(Boolean(data.is_running));

      const logBox = document.getElementById('console-logs');
      if (logBox && data.logs && data.logs.length > 0) {
        logBox.innerHTML = data.logs.map(formatConsoleLogEntry).join('');
        logBox.scrollTop = logBox.scrollHeight;
      }

      if (!data.is_running) {
        clearInterval(pollTimer);
        setGlobalBusyState(false);
        if (data.progress_percent === 100) {
          showToast("Generation batch completed successfully! 🎉", "success");
        }
        loadAnalyticsData();
      }
    } catch (e) {}
  };

  checkStatus();
  pollTimer = setInterval(checkStatus, 1000);
}

async function refreshLogs(isManual = false) {
  const btn = document.getElementById('btn-refresh-console');
  if (btn) btn.querySelector('.refresh-icon')?.classList.add('spinning');
  try {
    const res = await fetch('/api/status', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    const data = await res.json();
    updatePipelineMonitor(data);
    const logBox = document.getElementById('console-logs');
    if (logBox && data.logs && data.logs.length > 0) {
      logBox.innerHTML = data.logs.map(formatConsoleLogEntry).join('');
      logBox.scrollTop = logBox.scrollHeight;
    }
    if (isManual) showToast("Console logs synchronized! 🔄", "info", 1500);
  } catch (e) {
    if (isManual) showToast("Failed to refresh logs: " + e, "error");
  } finally {
    if (btn) {
      setTimeout(() => btn.querySelector('.refresh-icon')?.classList.remove('spinning'), 400);
    }
  }
}

async function loadAnalyticsData(isManual = false) {
  const btn = document.getElementById('btn-refresh-analytics');
  if (btn) btn.querySelector('.refresh-icon')?.classList.add('spinning');
  try {
    const res = await fetch('/api/stats', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const data = await res.json();
    document.getElementById('stat-total-videos').innerText = data.total_videos ?? 0;
    const ytMain = Number(data.youtube_main || 0);
    const ytShorts = Number(data.youtube_shorts || 0);
    document.getElementById('stat-yt-posts').innerText = (ytMain + ytShorts) || 0;
    document.getElementById('stat-fb-posts').innerText = Number(data.facebook_total || 0);
    document.getElementById('stat-tt-posts').innerText = Number(data.tiktok_total || 0);

    if (data.tokens) {
      document.getElementById('stat-tokens-spent').innerText = Number(data.tokens.total_tokens || 0).toLocaleString();
      document.getElementById('stat-avg-tokens').innerText = Number(data.tokens.avg_tokens_per_video || 0).toLocaleString();
      document.getElementById('stat-est-cost').innerText = data.tokens.estimated_cost_usd || "$0.0000";
      document.getElementById('stat-cost-per-vid').innerText = data.tokens.cost_per_video_usd || "$0.0000";
    }

    const tbody = document.getElementById('history-rows');
    if (tbody) {
      if (!data.recent_reports || data.recent_reports.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--text-muted);padding:24px;">No videos created yet. Enter a prompt in Studio to make one!</td></tr>';
      } else {
        tbody.innerHTML = data.recent_reports.map(r => {
          const idea = r.idea || {};
          const uploads = r.uploads || {};
          const title = idea.youtube_title || idea.concept_title || r.script_title || "Untitled Video";
          const genre = idea.genre_name || "General";
          const ts = (r.timestamp || r.video_id || "").slice(0, 19).replace("T", " ");
          const isSuccess = r.status === 'success';

          let badges = '';
          if (uploads.mode === 'dry_run') badges += '<span class="badge badge-dry">Test Run (No Upload)</span> ';
          if (uploads.youtube_main) badges += `<a class="badge badge-yt" href="https://youtube.com/watch?v=${uploads.youtube_main}" target="_blank">YouTube ↗</a> `;
          if (uploads.youtube_shorts) badges += `<a class="badge badge-yt" href="https://youtube.com/shorts/${uploads.youtube_shorts}" target="_blank">Shorts ↗</a> `;
          if (uploads.facebook || uploads.facebook_reel) badges += `<span class="badge badge-fb">Facebook ✓</span> `;
          if (uploads.tiktok) badges += `<span class="badge badge-tt">TikTok ✓</span> `;

          return `
            <tr>
              <td><span class="status-pill ${isSuccess ? 'status-success' : 'status-failed'}">${r.status}</span></td>
              <td style="font-weight:600;max-width:320px;">${title}</td>
              <td><span style="background:#1e2130;padding:2px 8px;border-radius:4px;font-size:11px;">${genre}</span></td>
              <td>${badges || '<span style="color:#666;">None</span>'}</td>
              <td style="font-size:11px;color:var(--text-muted);font-family:monospace;">${ts}</td>
            </tr>
          `;
        }).join('');
      }
    }
    if (isManual) showToast("Analytics refreshed!", "success", 1500);
  } catch (e) {
    if (isManual) showToast("Failed to refresh analytics: " + e, "error");
  } finally {
    if (btn) {
      setTimeout(() => btn.querySelector('.refresh-icon')?.classList.remove('spinning'), 400);
    }
  }
}

async function runHealthCheck() {
  if (isGenerationInProgress) {
    showToast("Cannot run API health check while video generation is active.", "warning");
    return;
  }
  const g = document.getElementById('diag-gemini');
  const p = document.getElementById('diag-pexels');
  const y = document.getElementById('diag-youtube');
  const f = document.getElementById('diag-fb');
  const t = document.getElementById('diag-tt');

  g.innerText = "Checking..."; p.innerText = "Checking...";
  y.innerText = "Checking..."; f.innerText = "Checking..."; t.innerText = "Checking...";

  try {
    const res = await fetch('/api/health-check', {
      method: 'POST',
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    const d = await res.json();

    const setDiag = (elem, ok, msg) => {
      elem.innerText = (ok ? "✅ " : "❌ ") + msg;
      elem.style.color = ok ? "var(--accent-green)" : "var(--accent-red)";
    };

    setDiag(g, d.gemini.ok, d.gemini.message);
    setDiag(p, d.pexels.ok, d.pexels.message);
    setDiag(y, d.youtube.ok, d.youtube.message);
    setDiag(f, d.facebook.ok, d.facebook.message);
    setDiag(t, d.tiktok.ok, d.tiktok.message);
    showToast("API health checks completed!", "success");
  } catch (e) {
    showToast("Health check failed: " + e, "error");
  }
}

// ── 7-DAY WEEKLY SCHEDULER ENGINE ──────────────────────────────────────────

const DAY_ORDER = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
let currentWeeklyConfig = null;

async function loadWeeklySchedule() {
  try {
    const res = await fetch('/api/scheduler/config', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    const cfg = await res.json();
    if (res.status === 200 && cfg && cfg.days && typeof cfg.days === 'object') {
      currentWeeklyConfig = cfg;
      renderWeeklyDays(cfg);
      updateDaemonButton(Boolean(cfg.daemon_running));
    } else {
      console.warn("Scheduler config not ready:", cfg);
    }
  } catch (e) {
    console.error("Error loading schedule:", e);
  }
}

function renderWeeklyDays(cfg) {
  const container = document.getElementById('weekly-days-container');
  if (!container || !cfg || !cfg.days) return;

  const days = cfg.days;
  let activeDays = 0;
  let totalPostingSlots = 0;

  const html = DAY_ORDER.map(dKey => {
    const day = days[dKey] || {};
    const isEnabled = day.enabled !== false;
    const timesRaw = Array.isArray(day.times) ? day.times.join(', ') : (day.times || '08:00 AM, 06:00 PM');
    const timesCount = timesRaw.split(',').map(s => s.trim()).filter(Boolean).length || 0;

    if (isEnabled) {
      activeDays++;
      totalPostingSlots += timesCount;
    }

    return `
      <div id="day-card-${dKey}" class="day-card ${isEnabled ? 'active-day' : 'disabled-day'}" style="padding:14px 18px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;">
          <div style="display:flex;align-items:center;gap:12px;min-width:160px;">
            <span style="font-size:24px;">${day.icon || '📅'}</span>
            <div>
              <div style="font-size:16px;font-weight:800;color:#fff;">${day.name || dKey.toUpperCase()}</div>
              <div style="font-size:11px;color:var(--text-muted);">${isEnabled ? 'Scheduled' : 'Paused'}</div>
            </div>
          </div>

          <div style="flex:1;min-width:240px;">
            <div class="form-group" style="margin:0;">
              <label for="sched-times-${dKey}" style="font-size:11px;color:var(--text-muted);margin-bottom:4px;display:block;">
                ⏰ Posting Times (12h AM/PM, comma-separated)
              </label>
              <input type="text" id="sched-times-${dKey}" name="times_${dKey}" class="text-input" style="padding:10px 14px;font-size:13px;font-family:'JetBrains Mono',monospace;" value="${timesRaw}" oninput="recalcWeeklySummary()" placeholder="e.g. 08:00 AM, 06:00 PM">
            </div>
          </div>

          <div style="display:flex;align-items:center;gap:10px;min-width:120px;justify-content:flex-end;">
            <label for="sched-enable-${dKey}" style="font-size:12px;font-weight:700;display:flex;align-items:center;gap:8px;cursor:pointer;color:#fff;background:#141724;padding:8px 12px;border-radius:8px;border:1px solid #23283d;">
              <input type="checkbox" id="sched-enable-${dKey}" name="enable_${dKey}" ${isEnabled ? 'checked' : ''} onchange="toggleDayCard('${dKey}')" style="accent-color:var(--accent-cyan);transform:scale(1.2);">
              <span>${isEnabled ? '🟢 Active' : '⚪ Paused'}</span>
            </label>
          </div>
        </div>
      </div>
    `;
  }).join('');

  container.innerHTML = html;
  document.getElementById('sched-active-days-count').innerText = `${activeDays} / 7 Days`;
  document.getElementById('sched-total-weekly-quota').innerText = `${totalPostingSlots} Slots / Week`;
}

function toggleDayCard(dKey) {
  const checkbox = document.getElementById(`sched-enable-${dKey}`);
  const card = document.getElementById(`day-card-${dKey}`);
  const label = checkbox.parentElement.querySelector('span');
  if (checkbox.checked) {
    card.classList.remove('disabled-day');
    card.classList.add('active-day');
    label.innerText = '🟢 Active';
  } else {
    card.classList.remove('active-day');
    card.classList.add('disabled-day');
    label.innerText = '⚪ Paused';
  }
  recalcWeeklySummary();
}

function recalcWeeklySummary() {
  let activeDays = 0;
  let totalPostingSlots = 0;

  DAY_ORDER.forEach(dKey => {
    const isChecked = document.getElementById(`sched-enable-${dKey}`)?.checked;
    if (isChecked) {
      activeDays++;
      const timesRaw = document.getElementById(`sched-times-${dKey}`)?.value || '';
      const timesCount = timesRaw.split(',').map(s => s.trim()).filter(Boolean).length || 0;
      totalPostingSlots += timesCount;
    }
  });

  document.getElementById('sched-active-days-count').innerText = `${activeDays} / 7 Days`;
  document.getElementById('sched-total-weekly-quota').innerText = `${totalPostingSlots} Slots / Week`;
}

async function saveWeeklySchedule() {
  if (isGenerationInProgress) {
    showToast("Cannot modify weekly schedule while video generation is running.", "warning");
    return;
  }
  if (!currentWeeklyConfig || typeof currentWeeklyConfig !== 'object') {
    currentWeeklyConfig = { enabled: true, days: {} };
  }
  if (!currentWeeklyConfig.days || typeof currentWeeklyConfig.days !== 'object') {
    currentWeeklyConfig.days = {};
  }

  DAY_ORDER.forEach(dKey => {
    const isEnabled = document.getElementById(`sched-enable-${dKey}`)?.checked ?? true;
    const timesRaw = document.getElementById(`sched-times-${dKey}`)?.value || '08:00 AM, 06:00 PM';
    const times = timesRaw.split(',').map(s => s.trim()).filter(Boolean);

    if (!currentWeeklyConfig.days[dKey] || typeof currentWeeklyConfig.days[dKey] !== 'object') {
      currentWeeklyConfig.days[dKey] = {};
    }

    currentWeeklyConfig.days[dKey].enabled = isEnabled;
    currentWeeklyConfig.days[dKey].times = times;
  });

  try {
    const res = await fetch('/api/scheduler/save', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      },
      body: JSON.stringify(currentWeeklyConfig)
    });
    const d = await res.json();
    showToast(d.message || "Schedule updated!", "success");
  } catch (e) {
    showToast("Failed to save schedule: " + e, "error");
  }
}

async function toggleSchedulerDaemon() {
  if (isGenerationInProgress) {
    showToast("Cannot toggle autopilot daemon while video generation is running.", "warning");
    return;
  }
  try {
    const res = await fetch('/api/scheduler/toggle-daemon', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + currentSessionToken
      },
      body: JSON.stringify({ action: 'toggle' })
    });
    const d = await res.json();
    updateDaemonButton(d.daemon_running);
    showToast(d.daemon_running ? "Autopilot Daemon Started! 🟢" : "Autopilot Daemon Stopped 🔴", d.daemon_running ? "success" : "info");
  } catch (e) {
    showToast("Toggle failed: " + e, "error");
  }
}

function updateDaemonButton(isRunning) {
  const btn = document.getElementById('btn-toggle-daemon');
  if (!btn) return;
  if (isRunning) {
    btn.innerHTML = '🟢 Autopilot Daemon: Active';
    btn.style.background = 'rgba(0, 240, 144, 0.12)';
    btn.style.color = 'var(--accent-green)';
    btn.style.borderColor = 'rgba(0, 240, 144, 0.3)';
  } else {
    btn.innerHTML = '🔴 Autopilot Daemon: Inactive';
    btn.style.background = '#181a28';
    btn.style.color = 'var(--text-muted)';
    btn.style.borderColor = 'var(--border)';
  }
}

function confirmRunToday() {
  if (isGenerationInProgress) {
    showToast("A video generation batch is currently running. Please wait for completion.", "warning");
    return;
  }
  const dayName = new Date().toLocaleDateString('en-US', { weekday: 'long' });
  showCyberModal({
    icon: '⚡',
    title: `Run Today's (${dayName}) Schedule?`,
    subtitle: `This will immediately generate and auto-post the video batch configured for ${dayName}.`,
    summaryItems: [
      { label: 'Day of Week', value: dayName },
      { label: 'Pipeline Mode', value: 'Live Auto-Post' }
    ],
    confirmText: 'Run Today Now ⚡',
    confirmStyle: 'linear-gradient(135deg, #00f090, #00b36b)',
    onConfirm: async () => {
      try {
        const res = await fetch('/api/scheduler/run-today', {
          method: 'POST',
          headers: { 'Authorization': 'Bearer ' + currentSessionToken }
        });
        const d = await res.json();
        showToast(d.message, "success");
        switchTab('studio');
        pollProgress();
      } catch (e) {
        showToast("Error triggering schedule: " + e, "error");
      }
    }
  });
}

async function loadStorageData() {
  try {
    const res = await fetch('/api/stats', {
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    if (!res.ok) return;
    const d = await res.json();
    const st = d.storage || {};
    const curElem = document.getElementById('stat-current-storage');
    const savElem = document.getElementById('stat-saved-storage');
    if (curElem) curElem.innerText = (st.current_usage_mb ?? 0) + " MB";
    if (savElem) savElem.innerText = (st.total_saved_mb ?? 0) + " MB";
  } catch (e) {}
}

function confirmCleanStorage() {
  if (isGenerationInProgress) {
    showToast("Cannot clean storage: video generation is currently active.", "warning");
    return;
  }
  const current = document.getElementById('stat-current-storage').innerText;
  const saved = document.getElementById('stat-saved-storage').innerText;

  showCyberModal({
    icon: '🧹',
    title: 'Purge Scratch Files & Cache',
    subtitle: 'Free up local disk space by clearing temporary media while keeping your analytics & video logs safe.',
    summaryItems: [
      { label: 'Current Output Storage', value: current },
      { label: 'Total Saved Space', value: saved },
      { label: 'Files Cleaned', value: 'Stock clips, audio temp tracks, scratch MP4s' },
      { label: 'Reports & History', value: 'Preserved (Safe)' }
    ],
    confirmText: 'Purge Scratch Media',
    confirmStyle: 'linear-gradient(135deg, #38bdf8, #0284c7)',
    onConfirm: executeCleanStorage
  });
}

async function executeCleanStorage() {
  try {
    const res = await fetch('/api/clean-storage', {
      method: 'POST',
      headers: { 'Authorization': 'Bearer ' + currentSessionToken }
    });
    const d = await res.json();
    showToast(`Cleaned successfully: ${d.freed_mb} MB freed!`, "success");
    loadStorageData();
  } catch (e) {
    showToast("Clean failed: " + e, "error");
  }
}

// Start app
initApp();
</script>
</body>
</html>
"""


# ── HTTP REQUEST HANDLER WITH AUTH & VAULT ───────────────────────────────────

class DashboardAPIHandler(http.server.BaseHTTPRequestHandler):

    def _send_json(self, data, status=200):
        try:
            body = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass

    def _get_client_ip(self):
        """Extract remote client IP address."""
        forwarded = self.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return self.client_address[0] if self.client_address else "127.0.0.1"

    def _get_session_token(self):
        """Extract session token from Authorization header or Cookie."""
        auth_hdr = self.headers.get("Authorization", "")
        if auth_hdr.startswith("Bearer "):
            t = auth_hdr.split("Bearer ", 1)[1].strip()
            if t and t not in ("null", "undefined"):
                return t

        cookie_hdr = self.headers.get("Cookie", "")
        if "session_token=" in cookie_hdr:
            for part in cookie_hdr.split(";"):
                part = part.strip()
                if part.startswith("session_token="):
                    t = part.split("session_token=", 1)[1].strip()
                    if t and t not in ("null", "undefined"):
                        return t
        return None

    def _require_auth(self):
        """Validate user authentication. Returns user dict or None."""
        token = self._get_session_token()
        if not token:
            self._send_json({"error": "Unauthorized", "message": "Authentication required"}, status=401)
            return None
        user = validate_session(token)
        if not user:
            self._send_json({"error": "Unauthorized", "message": "Session expired or invalid"}, status=401)
            return None

        # Automatically apply user's vault to runtime in memory
        apply_vault_to_runtime(user["user_id"])
        return user

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return

        if path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(DASHBOARD_HTML.encode("utf-8"))
            return

        try:
            # Protected auth endpoint: get current user
            if path == "/api/auth/me":
                user = self._require_auth()
                if not user:
                    return
                self._send_json(user)
                return

            # Protected: list all accounts (Admin only)
            if path == "/api/admin/users":
                user = self._require_auth()
                if not user:
                    return
                self._send_json(list_all_users())
                return

            # Protected security audit logs
            if path == "/api/auth/security-logs":
                user = self._require_auth()
                if not user:
                    return
                self._send_json(get_security_audit_logs(limit=30))
                return

            # Protected Key Vault
            if path == "/api/vault":
                user = self._require_auth()
                if not user:
                    return
                keys = get_user_vault(user["user_id"], mask_secrets=True)
                self._send_json(keys)
                return

            # Protected: status of generation
            if path == "/api/status":
                user = self._require_auth()
                if not user:
                    return
                if GENERATION_STATE.get("is_running") and GENERATION_STATE.get("start_time"):
                    elapsed = int(time.time() - GENERATION_STATE["start_time"])
                    GENERATION_STATE["elapsed_seconds"] = elapsed
                    total_est = GENERATION_STATE.get("estimated_total_seconds", 60)
                    progress = max(1, GENERATION_STATE.get("progress_percent", 5))
                    if progress < 100:
                        time_based_rem = max(2, total_est - elapsed)
                        pct_based_rem = int((elapsed / (progress / 100.0)) - elapsed) if progress > 15 else time_based_rem
                        remaining = max(1, int((time_based_rem * 0.35) + (pct_based_rem * 0.65)))
                    else:
                        remaining = 0
                    GENERATION_STATE["remaining_seconds"] = remaining
                self._send_json(GENERATION_STATE)
                return

            # Protected: weekly scheduler configuration
            if path == "/api/scheduler/config":
                user = self._require_auth()
                if not user:
                    return
                from scheduler import load_weekly_config, is_scheduler_daemon_running
                cfg = load_weekly_config()
                cfg["daemon_running"] = is_scheduler_daemon_running()
                self._send_json(cfg)
                return

            # Protected: aggregated stats
            if path == "/api/stats":
                user = self._require_auth()
                if not user:
                    return
                self._send_json(calculate_analytics())
                return

            # Available art styles
            if path == "/api/art-styles":
                from art_style_manager import ART_STYLES
                self._send_json(ART_STYLES)
                return

            # Protected: scheduled deployment queue
            if path == "/api/queue":
                user = self._require_auth()
                if not user:
                    return
                from scheduler import get_scheduled_queue_stats
                self._send_json(get_scheduled_queue_stats())
                return

            self._send_json({"error": "Not Found"}, status=404)
        except Exception as e:
            import traceback
            traceback.print_exc()
            try:
                self._send_json({"error": "Internal Server Error", "message": str(e)}, status=500)
            except Exception:
                pass

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(length) if length > 0 else b"{}"

        try:
            body = json.loads(post_data.decode("utf-8"))
        except Exception:
            body = {}

        ip = self._get_client_ip()
        user_agent = self.headers.get("User-Agent", "")

        # ── PUBLIC LOGIN ENDPOINT ────────────────────────────────────────────

        if path == "/api/auth/login":
            username = body.get("username")
            password = body.get("password")

            ok, res, token = authenticate_user(username, password, ip_address=ip, user_agent=user_agent)
            if ok:
                body_bytes = json.dumps({
                    "status": "success",
                    "user": res,
                    "session_token": token
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Set-Cookie", f"session_token={token}; Path=/; Max-Age=604800; SameSite=Lax")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body_bytes)))
                self.end_headers()
                self.wfile.write(body_bytes)
            else:
                self._send_json({"status": "error", "message": res}, status=400)
            return

        if path == "/api/auth/logout":
            token = self._get_session_token()
            terminate_session(token)
            body_bytes = json.dumps({"status": "success", "message": "Logged out."}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Set-Cookie", "session_token=; Path=/; Max-Age=0; SameSite=Lax")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body_bytes)))
            self.end_headers()
            self.wfile.write(body_bytes)
            return

        # ── PROTECTED ENDPOINTS ──────────────────────────────────────────────

        user = self._require_auth()
        if not user:
            return

        # Admin-Only Account Creation
        if path == "/api/admin/create-user":
            username = body.get("username")
            email = body.get("email")
            password = body.get("password")

            ok, res = create_user_by_admin(user["user_id"], username, email, password, is_admin=0, ip_address=ip)
            if ok:
                self._send_json({"status": "success", "user": res})
            else:
                self._send_json({"status": "error", "message": res}, status=400)
            return

        # Admin-Only Account Deletion
        if path == "/api/admin/delete-user":
            target_id = body.get("user_id")
            ok, msg = delete_user_by_admin(user["user_id"], target_id, ip_address=ip)
            if ok:
                self._send_json({"status": "success", "message": msg})
            else:
                self._send_json({"status": "error", "message": msg}, status=400)
            return

        if path == "/api/auth/change-password":
            current_pw = body.get("current_password")
            new_pw = body.get("new_password")
            ok, msg = change_user_password(user["user_id"], current_pw, new_pw, ip_address=ip)
            if ok:
                self._send_json({"status": "success", "message": msg})
            else:
                self._send_json({"status": "error", "message": msg}, status=400)
            return

        if path == "/api/vault/save":
            ok, msg = save_user_vault(user["user_id"], body)
            if ok:
                self._send_json({"status": "success", "message": msg})
            else:
                self._send_json({"status": "error", "message": msg}, status=400)
            return

        if path == "/api/generate":
            prompt = body.get("prompt", "").strip()
            count = int(body.get("count", 1))
            duration = int(body.get("duration", 60))
            art_style = body.get("art_style", "auto")
            dry_run = bool(body.get("dry_run", False))
            auto_queue = bool(body.get("auto_queue", False))

            started = start_generation_thread(prompt, count, duration, dry_run, art_style, auto_queue=auto_queue)
            if started:
                log_security_event("GENERATE_LAUNCHED", user_id=user["user_id"], ip_address=ip, details=f"Batch of {count} ({duration}s, Style: {art_style}, Dry-run: {dry_run}, Auto-queue: {auto_queue})")
                self._send_json({"status": "started", "message": "Video generation pipeline launched!"})
            else:
                self._send_json({"status": "busy", "message": "A video generation process is already in progress."}, status=409)
            return

        if path == "/api/generate/cancel":
            cancelled = cancel_generation()
            log_security_event("GENERATE_CANCELLED", user_id=user["user_id"], ip_address=ip, details="User cancelled active generation batch")
            self._send_json({"status": "cancelled" if cancelled else "idle", "message": "Generation aborted successfully."})
            return

        if path == "/api/queue/clear":
            from scheduler import clear_scheduled_queue
            clear_scheduled_queue()
            log_security_event("QUEUE_CLEARED", user_id=user["user_id"], ip_address=ip, details="Cleared daily deployment queue")
            self._send_json({"status": "success", "message": "Scheduled queue cleared successfully!"})
            return

        if path == "/api/queue/deploy-next":
            from scheduler import deploy_next_queued_video
            res = deploy_next_queued_video(dry_run=False)
            if res:
                log_security_event("QUEUE_DEPLOY_NEXT", user_id=user["user_id"], ip_address=ip, details=f"Deployed queued item {res.get('id')}")
                self._send_json({"status": "success", "item": res, "title": res.get("title")})
            else:
                self._send_json({"status": "empty", "message": "No pending videos in queue to deploy."}, status=200)
            return

        if path == "/api/health-check":
            from google_flow_engine import test_gemini_connection
            from uploader import test_pexels_api, test_youtube_api, test_facebook_api, test_tiktok_api

            g_ok, g_msg = test_gemini_connection()
            p_ok, p_msg = test_pexels_api()
            y_ok, y_msg = test_youtube_api()
            f_ok, f_msg = test_facebook_api()
            t_ok, t_msg = test_tiktok_api()

            self._send_json({
                "gemini": {"ok": g_ok, "message": g_msg},
                "pexels": {"ok": p_ok, "message": p_msg},
                "youtube": {"ok": y_ok, "message": y_msg},
                "facebook": {"ok": f_ok, "message": f_msg},
                "tiktok": {"ok": t_ok, "message": t_msg},
            })
            return

        if path == "/api/clean-storage":
            freed = cleanup_all_scratch_and_videos()
            log_security_event("STORAGE_CLEANED", user_id=user["user_id"], ip_address=ip, details=f"Freed {freed} MB")
            self._send_json({"status": "success", "freed_mb": freed})
            return

        # ── 7-DAY WEEKLY SCHEDULER ROUTES ────────────────────────────────────

        if path == "/api/scheduler/save":
            from scheduler import save_weekly_config, setup_schedule_jobs
            ok = save_weekly_config(body)
            setup_schedule_jobs()
            log_security_event("SCHEDULER_SAVED", user_id=user["user_id"], ip_address=ip, details="Updated 7-Day Weekly Schedule Matrix")
            self._send_json({"status": "success" if ok else "error", "message": "7-Day Weekly Schedule saved successfully!"})
            return

        if path == "/api/scheduler/toggle-daemon":
            from scheduler import start_scheduler_daemon, stop_scheduler_daemon, is_scheduler_daemon_running
            action = body.get("action", "toggle")
            if action == "start":
                start_scheduler_daemon()
            elif action == "stop":
                stop_scheduler_daemon()
            else:
                if is_scheduler_daemon_running():
                    stop_scheduler_daemon()
                else:
                    start_scheduler_daemon()
            running = is_scheduler_daemon_running()
            log_security_event("SCHEDULER_DAEMON_TOGGLE", user_id=user["user_id"], ip_address=ip, details=f"Daemon active: {running}")
            self._send_json({"status": "success", "daemon_running": running})
            return

        if path == "/api/scheduler/run-today":
            from scheduler import run_today_now
            day_ran = run_today_now()
            log_security_event("SCHEDULER_RUN_TODAY", user_id=user["user_id"], ip_address=ip, details=f"Manual trigger for {day_ran.capitalize()}")
            self._send_json({"status": "success", "message": f"Launched today's ({day_ran.capitalize()}) scheduled pipeline!"})
            return

        self._send_json({"error": "Not Found"}, status=404)


# ── LAUNCH SERVER ────────────────────────────────────────────────────

def run_dashboard_server(port=PORT):
    server = http.server.HTTPServer(("127.0.0.1", port), DashboardAPIHandler)
    print("=" * 65)
    print(f"🔒 AI CONTENT MACHINE — SECURE STUDIO & VAULT")
    print(f"Server URL: http://localhost:{port}")
    print(f"Admin Login: admin / Admin@2026")
    print(f"Security:   PBKDF2-HMAC-SHA256 Auth & AES-128/256 Key Vault")
    print(f"Storage:    Zero-Plaintext (.env Sanitized)")
    print("=" * 65)

    try:
        webbrowser.open(f"http://localhost:{port}")
    except Exception:
        pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Dashboard server...")
        server.server_close()


if __name__ == "__main__":
    if "--test" in sys.argv:
        print("Testing Dashboard server configuration...")
        print("Total registered users:", count_users())
        sys.exit(0)

    run_dashboard_server()
