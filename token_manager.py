"""
token_manager.py
================
Automatically manages your Facebook Page access token so it
never expires and breaks your uploads.

HOW FACEBOOK TOKENS WORK:
  Short-lived token  → expires in 1-2 hours (what you get from Graph Explorer)
  Long-lived token   → expires in 60 days
  Never-expiring token → Page token derived from long-lived user token

This script:
  1. Takes your short-lived token and exchanges it for a 60-day token
  2. Stores the token + expiry date in: output/fb_token.json
  3. Before every upload, checks if token is near expiry (< 7 days left)
  4. If near expiry, automatically refreshes it
  5. Sends you a warning if refresh fails (so you can fix it manually)

FIRST-TIME SETUP:
  1. Go to https://developers.facebook.com/tools/explorer/
  2. Select your App
  3. Click "Get User Access Token"
  4. Add permissions: pages_manage_posts, pages_read_engagement, pages_show_list
  5. Click "Generate Access Token" and copy it
  6. Run: python token_manager.py --setup YOUR_TOKEN_HERE
     Example: python token_manager.py --setup EAAxxxxxx

THAT'S IT. After setup, tokens refresh automatically forever.
"""

import os
import sys
import json
import datetime
import requests
from dotenv import load_dotenv, set_key

load_dotenv()

TOKEN_FILE   = os.path.join("output", "fb_token.json")
ENV_FILE     = ".env"
WARN_DAYS    = 7   # warn when fewer than 7 days left
REFRESH_DAYS = 5   # auto-refresh when fewer than 5 days left


# ── TOKEN FILE MANAGEMENT ─────────────────────────────────────────────────────

def load_token_data():
    """Load stored token data (token + expiry + page info)."""
    if os.path.exists(TOKEN_FILE):
        try:
            with open(TOKEN_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_token_data(data):
    """Save token data to file."""
    os.makedirs("output", exist_ok=True)
    with open(TOKEN_FILE, "w") as f:
        json.dump(data, f, indent=2)
    print(f"[TOKEN] Token data saved to {TOKEN_FILE}")


def update_env_token(token):
    """Update the FACEBOOK_PAGE_ACCESS_TOKEN in .env file."""
    try:
        set_key(ENV_FILE, "FACEBOOK_PAGE_ACCESS_TOKEN", token)
        print(f"[TOKEN] .env updated with new token")
    except Exception as e:
        print(f"[TOKEN] Could not update .env automatically: {e}")
        print(f"[TOKEN] Manually update FACEBOOK_PAGE_ACCESS_TOKEN in .env")


# ── TOKEN EXCHANGE ────────────────────────────────────────────────────────────

def get_app_credentials():
    """
    Get Facebook App ID and App Secret from environment.
    You need to add these to your .env file.
    """
    app_id     = os.getenv("FACEBOOK_APP_ID", "")
    app_secret = os.getenv("FACEBOOK_APP_SECRET", "")

    if not app_id or not app_secret:
        print("\n[TOKEN] ERROR: Missing FACEBOOK_APP_ID or FACEBOOK_APP_SECRET in .env")
        print("\nHow to find them:")
        print("  1. Go to https://developers.facebook.com/apps/")
        print("  2. Select your app")
        print("  3. Go to Settings > Basic")
        print("  4. Copy App ID and App Secret")
        print("  5. Add to .env:")
        print("     FACEBOOK_APP_ID=your_app_id_here")
        print("     FACEBOOK_APP_SECRET=your_app_secret_here")
        return None, None

    return app_id, app_secret


def exchange_for_long_lived_token(short_token):
    """
    Exchange a short-lived user token for a 60-day long-lived token.
    Returns (long_lived_token, expires_in_seconds) or (None, None)
    """
    app_id, app_secret = get_app_credentials()
    if not app_id:
        return None, None

    print("[TOKEN] Exchanging short-lived token for 60-day token...")

    resp = requests.get(
        "https://graph.facebook.com/oauth/access_token",
        params={
            "grant_type":        "fb_exchange_token",
            "client_id":         app_id,
            "client_secret":     app_secret,
            "fb_exchange_token": short_token,
        },
        timeout=15
    )

    if resp.status_code != 200:
        print(f"[TOKEN] Exchange failed: {resp.status_code} — {resp.text}")
        return None, None

    data = resp.json()
    token      = data.get("access_token")
    expires_in = data.get("expires_in", 5184000)  # default 60 days

    if token:
        expiry_dt = datetime.datetime.now() + datetime.timedelta(seconds=expires_in)
        days_left = expires_in // 86400
        print(f"[TOKEN] Got 60-day token! Expires: {expiry_dt.strftime('%Y-%m-%d')} ({days_left} days)")
        return token, expiry_dt.isoformat()

    print(f"[TOKEN] No token in response: {data}")
    return None, None


def get_page_token(long_lived_user_token, page_id_hint=""):
    """
    Get a Page Access Token from a long-lived User token.
    Page tokens tied to long-lived user tokens never expire!

    Returns (page_token, page_id, page_name) or (None, None, None)
    """
    print("[TOKEN] Fetching Page Access Token (never-expiring)...")

    resp = requests.get(
        "https://graph.facebook.com/v19.0/me/accounts",
        params={"access_token": long_lived_user_token},
        timeout=15
    )

    if resp.status_code != 200:
        print(f"[TOKEN] Could not fetch pages: {resp.status_code} — {resp.text}")
        return None, None, None

    pages = resp.json().get("data", [])

    if not pages:
        print("[TOKEN] No pages found. Make sure you authorized with a Facebook PAGE admin account.")
        return None, None, None

    # Match by page_id_hint, or use first page
    page = None
    for p in pages:
        if page_id_hint and p.get("id") == str(page_id_hint):
            page = p
            break
    if not page:
        page = pages[0]

    page_token = page.get("access_token")
    page_id    = page.get("id")
    page_name  = page.get("name", "Unknown Page")

    print(f"[TOKEN] Got Page token for: {page_name} (ID: {page_id})")
    print(f"[TOKEN] This token NEVER expires (tied to long-lived user token)")

    return page_token, page_id, page_name


# ── SETUP FLOW ────────────────────────────────────────────────────────────────

def setup_token(short_lived_token):
    """
    Full setup: short token → long-lived → page token → save everything.
    Call this once with your Graph Explorer token.
    """
    print("\n" + "="*50)
    print("FACEBOOK TOKEN SETUP")
    print("="*50 + "\n")

    # Step 1: Exchange for 60-day token
    long_token, expiry = exchange_for_long_lived_token(short_lived_token)
    if not long_token:
        print("\n[TOKEN] Setup failed at step 1 (exchange for long-lived token)")
        return False

    # Step 2: Get Page token (never expires!)
    page_id_hint = os.getenv("FACEBOOK_PAGE_ID", "")
    page_token, page_id, page_name = get_page_token(long_token, page_id_hint)

    if page_token:
        # Page tokens never expire — use these going forward
        token_to_use  = page_token
        token_expiry  = "never"
        token_type    = "page_token"
        print(f"\n[TOKEN] Using never-expiring Page Token for: {page_name}")
    else:
        # Fallback to long-lived user token (60 days)
        token_to_use = long_token
        token_expiry = expiry
        token_type   = "long_lived_user"
        print(f"\n[TOKEN] Using 60-day long-lived token (page token unavailable)")

    # Step 3: Save everything
    token_data = {
        "access_token":       token_to_use,
        "long_lived_token":   long_token,
        "token_type":         token_type,
        "expires":            token_expiry,
        "page_id":            page_id or page_id_hint,
        "page_name":          page_name or "Your Page",
        "last_refreshed":     datetime.datetime.now().isoformat(),
        "setup_complete":     True,
    }
    save_token_data(token_data)

    # Step 4: Update .env
    update_env_token(token_to_use)
    if page_id:
        try:
            set_key(ENV_FILE, "FACEBOOK_PAGE_ID", str(page_id))
            print(f"[TOKEN] .env FACEBOOK_PAGE_ID updated to: {page_id}")
        except Exception:
            pass

    print(f"\n✅ Facebook token setup complete!")
    print(f"   Page: {page_name}")
    print(f"   Token type: {token_type}")
    print(f"   Expires: {token_expiry}")
    print(f"\n   Your system will now upload to Facebook automatically.")
    return True


# ── AUTO-REFRESH CHECK ─────────────────────────────────────────────────────────

def check_and_refresh_token():
    """
    Called automatically before every upload batch.
    - If token is a never-expiring page token: do nothing
    - If token expires in < 5 days: try to refresh it
    - If token is already expired: warn loudly

    Returns the current best token string, or None if unavailable.
    """
    import config
    token_data = load_token_data()

    # If no token file: fall back to .env token without warning
    if not token_data:
        return config.FACEBOOK_PAGE_ACCESS_TOKEN or None

    token      = token_data.get("access_token")
    token_type = token_data.get("token_type", "unknown")
    expires    = token_data.get("expires", "")

    # Never-expiring page token — always good
    if token_type == "page_token" or expires == "never":
        return token

    # Parse expiry date
    if expires:
        try:
            expiry_dt = datetime.datetime.fromisoformat(expires)
            days_left = (expiry_dt - datetime.datetime.now()).days

            if days_left < 0:
                print(f"\n[TOKEN] ⚠️  Facebook token EXPIRED {abs(days_left)} day(s) ago!")
                print("[TOKEN] Run: python token_manager.py --setup YOUR_NEW_TOKEN")
                return None

            if days_left < REFRESH_DAYS:
                print(f"[TOKEN] Token expires in {days_left} day(s). Attempting auto-refresh...")
                long_token = token_data.get("long_lived_token")
                if long_token:
                    # Try to get a fresh page token from the long-lived token
                    page_id_hint = token_data.get("page_id", "")
                    new_page_token, _, _ = get_page_token(long_token, page_id_hint)
                    if new_page_token:
                        token_data["access_token"] = new_page_token
                        token_data["token_type"]   = "page_token"
                        token_data["expires"]      = "never"
                        token_data["last_refreshed"] = datetime.datetime.now().isoformat()
                        save_token_data(token_data)
                        update_env_token(new_page_token)
                        print("[TOKEN] ✅ Auto-refreshed to never-expiring page token!")
                        return new_page_token

                if days_left < WARN_DAYS:
                    print(f"\n[TOKEN] ⚠️  Facebook token expires in {days_left} days!")
                    print("[TOKEN] Run: python token_manager.py --setup YOUR_NEW_TOKEN")

        except Exception as e:
            print(f"[TOKEN] Could not parse expiry date: {e}")

    return token


def get_active_token():
    """
    Get the best available Facebook token right now.
    Priority: token_file > .env
    """
    refreshed = check_and_refresh_token()
    if refreshed:
        return refreshed

    import config
    return config.FACEBOOK_PAGE_ACCESS_TOKEN


def get_active_page_id():
    """Get the Facebook Page ID (from token file if available, else .env)."""
    token_data = load_token_data()
    if token_data.get("page_id"):
        return str(token_data["page_id"])

    import config
    return config.FACEBOOK_PAGE_ID


# ── TOKEN STATUS ──────────────────────────────────────────────────────────────

def show_status():
    """Print current token status."""
    token_data = load_token_data()

    print("\n" + "="*50)
    print("FACEBOOK TOKEN STATUS")
    print("="*50)

    if not token_data:
        print("No token file found.")
        print("Run: python token_manager.py --setup YOUR_TOKEN")
        return

    print(f"Page:         {token_data.get('page_name', 'Unknown')}")
    print(f"Page ID:      {token_data.get('page_id', 'Unknown')}")
    print(f"Token type:   {token_data.get('token_type', 'unknown')}")
    print(f"Expires:      {token_data.get('expires', 'unknown')}")
    print(f"Last refresh: {token_data.get('last_refreshed', 'never')[:19]}")

    expires = token_data.get("expires", "")
    if expires == "never":
        print("\n✅ Token NEVER expires — you're all set!")
    elif expires:
        try:
            expiry_dt = datetime.datetime.fromisoformat(expires)
            days_left = (expiry_dt - datetime.datetime.now()).days
            if days_left > WARN_DAYS:
                print(f"\n✅ Token valid for {days_left} more days")
            elif days_left >= 0:
                print(f"\n⚠️  Token expires in {days_left} days — refresh soon!")
                print("Run: python token_manager.py --setup YOUR_NEW_TOKEN")
            else:
                print(f"\n❌ Token EXPIRED {abs(days_left)} days ago!")
                print("Run: python token_manager.py --setup YOUR_NEW_TOKEN")
        except Exception:
            print(f"\nExpires: {expires}")


# ── ENTRY POINT ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs("output", exist_ok=True)

    if "--setup" in sys.argv:
        idx = sys.argv.index("--setup")
        if idx + 1 < len(sys.argv):
            token = sys.argv[idx + 1]
            setup_token(token)
        else:
            print("Usage: python token_manager.py --setup YOUR_SHORT_LIVED_TOKEN")
            print("\nGet your token at: https://developers.facebook.com/tools/explorer/")

    elif "--status" in sys.argv:
        show_status()

    elif "--refresh" in sys.argv:
        result = check_and_refresh_token()
        if result:
            print(f"[TOKEN] Active token: {result[:25]}...")
        else:
            print("[TOKEN] No valid token available")

    else:
        print("Facebook Token Manager")
        print("======================")
        print("Commands:")
        print("  python token_manager.py --setup YOUR_TOKEN    # First-time setup")
        print("  python token_manager.py --status              # Check token status")
        print("  python token_manager.py --refresh             # Force refresh check")
        print()
        show_status()
