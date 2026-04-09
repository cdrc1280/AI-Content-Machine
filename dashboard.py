"""
dashboard.py
============
Opens a browser dashboard showing:
- Every video produced (title, genre, thumbnail)
- Upload status for each platform
- Links to live YouTube/Facebook videos
- Series progress tracker
- Today's schedule

Run: python dashboard.py
Then open: http://localhost:8765 in your browser
"""

import os
import json
import glob
import datetime
import http.server
import threading
import webbrowser
import config

PORT = 8765


def load_all_run_reports():
    """Load all run report JSON files from the output directory."""
    reports = []
    pattern = os.path.join(config.OUTPUT_DIR, "run_report_*.json")
    for path in sorted(glob.glob(pattern), reverse=True):
        try:
            with open(path) as f:
                data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        item["_report_file"] = os.path.basename(path)
                        reports.append(item)
                else:
                    data["_report_file"] = os.path.basename(path)
                    reports.append(data)
        except Exception:
            continue
    return reports


def load_series_tracker():
    """Load ongoing series info."""
    path = os.path.join(config.OUTPUT_DIR, "series_tracker.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {"active_series": [], "completed_series": []}


def count_videos():
    """Count videos in the output folder."""
    pattern = os.path.join(config.VIDEOS_DIR, "*.mp4")
    return len(glob.glob(pattern))


def build_html_dashboard():
    """Generate the full HTML dashboard page."""
    reports = load_all_run_reports()
    series  = load_series_tracker()
    now     = datetime.datetime.now()
    total_videos = count_videos()

    # Count platform successes
    yt_success = fb_success = tt_success = 0
    for r in reports:
        uploads = r.get("uploads") or r.get("upload_results", {})
        if uploads:
            if uploads.get("youtube_main") or uploads.get("youtube"):
                yt_success += 1
            if uploads.get("facebook"):
                fb_success += 1
            if uploads.get("tiktok"):
                tt_success += 1

    # Active series rows
    series_html = ""
    for s in series.get("active_series", []):
        ep  = s.get("current_episode", 1)
        tot = s.get("total_episodes", 10)
        pct = int((ep / tot) * 100)
        series_html += f"""
        <div class="series-card">
          <div class="series-title">{s.get("title") or s.get("genre_id","Series")}</div>
          <div class="series-ep">Episode {ep} / {tot}</div>
          <div class="progress-bar"><div class="progress-fill" style="width:{pct}%"></div></div>
        </div>"""

    if not series_html:
        series_html = '<p style="color:#888;font-size:13px;">No active series yet.</p>'

    # Video cards
    cards_html = ""
    for r in reports[:30]:  # show last 30
        idea    = r.get("idea", {})
        uploads = r.get("uploads") or {}
        status  = r.get("status", "unknown")
        ts      = r.get("video_id", "")[:15].replace("_", " ")

        title   = idea.get("youtube_title") or idea.get("concept_title", "Untitled")
        genre   = idea.get("genre_name", "")
        title_s = title[:55] + "..." if len(title) > 55 else title

        # Build platform badges
        yt_id     = uploads.get("youtube_main") or uploads.get("youtube")
        yt_sh_id  = uploads.get("youtube_shorts")
        fb_id     = uploads.get("facebook")
        fb_reel   = uploads.get("facebook_reel")
        tt_id     = uploads.get("tiktok")

        def badge(label, link, color):
            if link:
                return f'<a class="badge badge-ok" href="{link}" target="_blank">{label} ✓</a>'
            return f'<span class="badge badge-skip">{label}</span>'

        yt_link   = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None
        yt_sh_lnk = f"https://www.youtube.com/shorts/{yt_sh_id}" if yt_sh_id else None

        badges = (
            badge("YouTube", yt_link, "#f00") +
            badge("YT Short", yt_sh_lnk, "#f00") +
            badge("Facebook", None if not fb_id else "#", "#3b5998") +
            badge("TikTok", None if not tt_id else "#", "#000")
        )

        status_dot = "🟢" if status == "success" else "🔴"

        cards_html += f"""
        <div class="video-card">
          <div class="card-header">
            <span class="status-dot">{status_dot}</span>
            <span class="card-genre">{genre}</span>
            <span class="card-ts">{ts}</span>
          </div>
          <div class="card-title">{title_s}</div>
          <div class="card-badges">{badges}</div>
        </div>"""

    if not cards_html:
        cards_html = '<div style="color:#888;padding:2rem;text-align:center;">No videos yet. Run <code>python main.py</code> to start!</div>'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Content Machine — Dashboard</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: #0f0f13; color: #e8e8e8; min-height: 100vh; }}
  header {{ background: #18181f; border-bottom: 2px solid #ff3c3c;
             padding: 18px 32px; display: flex; align-items: center;
             justify-content: space-between; }}
  header h1 {{ font-size: 20px; font-weight: 700; color: #fff; }}
  header .sub {{ font-size: 12px; color: #888; margin-top: 3px; }}
  .refresh {{ background: #ff3c3c; color: #fff; border: none; padding: 8px 18px;
               border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 600; }}
  .refresh:hover {{ background: #ff6666; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 28px 24px; }}

  /* Stats row */
  .stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px;
             margin-bottom: 32px; }}
  .stat-card {{ background: #18181f; border: 1px solid #2a2a35;
                border-radius: 10px; padding: 18px; text-align: center; }}
  .stat-number {{ font-size: 36px; font-weight: 700; color: #ff3c3c; }}
  .stat-label {{ font-size: 12px; color: #888; margin-top: 4px; text-transform: uppercase;
                  letter-spacing: .5px; }}

  /* Two-column layout */
  .main-grid {{ display: grid; grid-template-columns: 1fr 320px; gap: 24px; }}

  /* Video cards */
  .section-title {{ font-size: 15px; font-weight: 600; color: #fff;
                    margin-bottom: 14px; text-transform: uppercase;
                    letter-spacing: .5px; }}
  .video-card {{ background: #18181f; border: 1px solid #2a2a35;
                  border-radius: 10px; padding: 14px 16px; margin-bottom: 10px; }}
  .card-header {{ display: flex; align-items: center; gap: 8px;
                   margin-bottom: 6px; font-size: 12px; }}
  .status-dot {{ font-size: 10px; }}
  .card-genre {{ background: #2a2a35; padding: 2px 8px; border-radius: 4px;
                  color: #aaa; font-size: 11px; }}
  .card-ts {{ color: #555; font-size: 11px; margin-left: auto; }}
  .card-title {{ font-size: 14px; font-weight: 600; color: #eee;
                  margin-bottom: 8px; line-height: 1.4; }}
  .card-badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .badge {{ font-size: 11px; padding: 3px 10px; border-radius: 4px;
             font-weight: 600; text-decoration: none; }}
  .badge-ok {{ background: #1a3a1a; color: #5f5; border: 1px solid #3a5a3a; }}
  .badge-ok:hover {{ background: #2a4a2a; }}
  .badge-skip {{ background: #2a2a2a; color: #666; border: 1px solid #333; }}

  /* Sidebar */
  .sidebar {{ display: flex; flex-direction: column; gap: 20px; }}
  .sidebar-box {{ background: #18181f; border: 1px solid #2a2a35;
                   border-radius: 10px; padding: 18px; }}
  .series-card {{ margin-bottom: 14px; padding-bottom: 14px;
                   border-bottom: 1px solid #2a2a35; }}
  .series-card:last-child {{ border-bottom: none; margin-bottom: 0; }}
  .series-title {{ font-size: 13px; font-weight: 600; color: #eee; margin-bottom: 4px; }}
  .series-ep {{ font-size: 11px; color: #888; margin-bottom: 6px; }}
  .progress-bar {{ background: #2a2a35; border-radius: 4px; height: 6px; overflow: hidden; }}
  .progress-fill {{ background: #ff3c3c; height: 100%; border-radius: 4px; transition: width .3s; }}

  .schedule-row {{ display: flex; justify-content: space-between;
                    font-size: 13px; padding: 8px 0;
                    border-bottom: 1px solid #2a2a35; }}
  .schedule-row:last-child {{ border-bottom: none; }}
  .schedule-time {{ color: #ff3c3c; font-weight: 600; font-family: monospace; }}
  .schedule-status {{ font-size: 11px; color: #888; }}

  code {{ background: #2a2a35; padding: 2px 6px; border-radius: 4px;
           font-size: 12px; color: #ff8; }}

  @media (max-width: 768px) {{
    .stats {{ grid-template-columns: repeat(2, 1fr); }}
    .main-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<header>
  <div>
    <h1>🤖 AI Content Machine</h1>
    <div class="sub">Auto-updated — {now.strftime('%Y-%m-%d %H:%M:%S')}</div>
  </div>
  <button class="refresh" onclick="location.reload()">↻ Refresh</button>
</header>

<div class="container">

  <!-- Stats -->
  <div class="stats">
    <div class="stat-card">
      <div class="stat-number">{len(reports)}</div>
      <div class="stat-label">Total Videos Made</div>
    </div>
    <div class="stat-card">
      <div class="stat-number">{yt_success}</div>
      <div class="stat-label">YouTube Uploads</div>
    </div>
    <div class="stat-card">
      <div class="stat-number">{fb_success}</div>
      <div class="stat-label">Facebook Posts</div>
    </div>
    <div class="stat-card">
      <div class="stat-number">{tt_success}</div>
      <div class="stat-label">TikTok Posts</div>
    </div>
  </div>

  <div class="main-grid">
    <!-- Video history -->
    <div>
      <div class="section-title">📹 Video History (last 30)</div>
      {cards_html}
    </div>

    <!-- Sidebar -->
    <div class="sidebar">

      <!-- Active Series -->
      <div class="sidebar-box">
        <div class="section-title">📺 Active Series</div>
        {series_html}
      </div>

      <!-- Schedule -->
      <div class="sidebar-box">
        <div class="section-title">⏰ Daily Schedule</div>
        <div class="schedule-row">
          <span class="schedule-time">08:00</span>
          <span>Morning batch (2 videos)</span>
        </div>
        <div class="schedule-row">
          <span class="schedule-time">18:00</span>
          <span>Evening batch (2 videos)</span>
        </div>
        <div style="margin-top:12px;font-size:12px;color:#666;line-height:1.6;">
          To change schedule, edit <code>scheduler.py</code><br>
          SCHEDULE and VIDEOS_PER_RUN variables.
        </div>
      </div>

      <!-- Quick commands -->
      <div class="sidebar-box">
        <div class="section-title">⚡ Quick Commands</div>
        <div style="font-size:12px;color:#888;line-height:2;">
          Run 1 video now:<br>
          <code>python main.py</code><br><br>
          Run 3 videos:<br>
          <code>python main.py --count=3</code><br><br>
          Test (no upload):<br>
          <code>python main.py --dry-run</code><br><br>
          Start scheduler:<br>
          <code>python scheduler.py</code><br><br>
          Fix Facebook:<br>
          <code>python fix_facebook.py</code>
        </div>
      </div>

    </div>
  </div>
</div>

<script>
  // Auto-refresh every 60 seconds
  setTimeout(() => location.reload(), 60000);
</script>
</body>
</html>"""

    return html


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        html = build_html_dashboard()
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def log_message(self, fmt, *args):
        pass  # Suppress request logs


def run_dashboard():
    """Start the dashboard server and open in browser."""
    server = http.server.HTTPServer(("localhost", PORT), DashboardHandler)

    print(f"\n🖥️  Dashboard running at: http://localhost:{PORT}")
    print("   Auto-refreshes every 60 seconds")
    print("   Press Ctrl+C to stop\n")

    # Open browser after short delay
    def open_browser():
        import time
        time.sleep(1)
        webbrowser.open(f"http://localhost:{PORT}")

    t = threading.Thread(target=open_browser, daemon=True)
    t.start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
        server.shutdown()


if __name__ == "__main__":
    run_dashboard()
