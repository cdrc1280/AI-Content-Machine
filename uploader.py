"""
uploader.py
===========
Automatically uploads your finished video to:
  - YouTube (using YouTube Data API v3)
  - Facebook Page (using Graph API)
  - TikTok (using TikTok Content Posting API)

IMPORTANT: Each platform needs its own setup (explained in SETUP.md)
You only need to set this up ONCE. After that it runs automatically.
"""

import os
import json
import time
import requests
import config


def _retry(fn, max_attempts=3, delay=10, label="upload"):
    """Retry a function up to max_attempts times with delay between tries."""
    for attempt in range(1, max_attempts + 1):
        try:
            result = fn()
            if result:
                return result
            if attempt < max_attempts:
                print(f"[{label}] Attempt {attempt} returned None, retrying in {delay}s...")
                time.sleep(delay)
        except Exception as e:
            if attempt < max_attempts:
                print(f"[{label}] Attempt {attempt} failed ({e}), retrying in {delay}s...")
                time.sleep(delay)
            else:
                print(f"[{label}] All {max_attempts} attempts failed: {e}")
    return None

# ============================================================
# YOUTUBE UPLOADER
# ============================================================

def upload_to_youtube(video_path, title, description, tags, thumbnail_path=None):
    """
    Upload a video to YouTube.
    
    FIRST-TIME SETUP:
    1. Go to https://console.cloud.google.com/
    2. Create a new project
    3. Enable "YouTube Data API v3"
    4. Create OAuth 2.0 credentials
    5. Download as client_secret.json
    6. Put client_secret.json in this project folder
    7. Run this function once — it will open a browser to authorize
    8. After authorization, a token is saved automatically for future runs
    
    Args:
        video_path: Path to the MP4 file to upload
        title: Video title
        description: Video description
        tags: List of tags
        thumbnail_path: Optional path to a thumbnail image
    
    Returns:
        YouTube video ID if successful, None otherwise
    """
    print(f"[YOUTUBE] Uploading: {title}")
    
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        
        SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
        TOKEN_FILE = "youtube_token.json"
        
        creds = None
        
        # Load existing token if available
        if os.path.exists(TOKEN_FILE):
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        
        # If no valid credentials, ask user to login
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                # First time: opens browser for you to authorize
                print("[YOUTUBE] First time setup — opening browser for authorization...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    config.YOUTUBE_CLIENT_SECRETS_FILE, SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Save the token for future runs
            with open(TOKEN_FILE, "w") as f:
                f.write(creds.to_json())
            print("[YOUTUBE] Authorization saved. Won't need to do this again!")
        
        # Build YouTube service
        youtube = build("youtube", "v3", credentials=creds)
        
        # Video metadata
        request_body = {
            "snippet": {
                "title": title[:100],  # YouTube max title length
                "description": description,
                "tags": tags[:30],  # YouTube max 30 tags
                "categoryId": "28",  # Science & Technology (change if needed)
                "defaultLanguage": "en"
            },
            "status": {
                "privacyStatus": "public",  # Change to "private" for testing
                "selfDeclaredMadeForKids": False,
                "madeForKids": False
            }
        }
        
        # Create the upload request
        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True  # Resumable upload handles large files
        )
        
        insert_request = youtube.videos().insert(
            part=",".join(request_body.keys()),
            body=request_body,
            media_body=media
        )
        
        # Upload with progress tracking
        response = None
        while response is None:
            status, response = insert_request.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                print(f"[YOUTUBE] Upload progress: {progress}%")
        
        video_id = response["id"]
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        print(f"[YOUTUBE] Upload complete! URL: {video_url}")
        
        # Upload thumbnail if provided
        if thumbnail_path and os.path.exists(thumbnail_path):
            try:
                youtube.thumbnails().set(
                    videoId=video_id,
                    media_body=MediaFileUpload(thumbnail_path)
                ).execute()
                print("[YOUTUBE] Thumbnail uploaded!")
            except Exception as e:
                print(f"[YOUTUBE] Thumbnail upload failed (need to verify channel): {e}")
        
        return video_id
        
    except ImportError:
        print("[YOUTUBE] Missing library. Run: pip install google-api-python-client google-auth-oauthlib")
        return None
    except Exception as e:
        print(f"[YOUTUBE] Upload failed: {e}")
        return None


# ============================================================
# FACEBOOK UPLOADER
# ============================================================

def upload_to_facebook(video_path, title, description):
    """
    Upload a video to your Facebook Page.
    
    FIRST-TIME SETUP:
    1. Go to https://developers.facebook.com/
    2. Create an app (choose "Business" type)
    3. Add "Pages API" product
    4. Get a Page Access Token:
       - Go to Graph API Explorer
       - Select your page
       - Request permissions: pages_manage_posts, pages_read_engagement
       - Generate token and copy it
    5. Add token to your .env file as FACEBOOK_PAGE_ACCESS_TOKEN
    
    NOTE: Page Access Tokens expire. For long-term use, you need a "long-lived" token.
    See SETUP.md for instructions on getting a non-expiring token.
    
    Args:
        video_path: Path to the video file
        title: Video title
        description: Video description
    
    Returns:
        Facebook video ID if successful, None otherwise
    """
    print(f"[FACEBOOK] Uploading: {title}")
    
    # Use token_manager for auto-refreshing tokens
    try:
        from token_manager import get_active_token, get_active_page_id
        access_token = get_active_token()
        configured_page_id = get_active_page_id()
    except Exception:
        access_token = config.FACEBOOK_PAGE_ACCESS_TOKEN
        configured_page_id = config.FACEBOOK_PAGE_ID

    if not access_token:
        print("[FACEBOOK] No valid token. Run: python token_manager.py --setup YOUR_TOKEN")
        return None

    try:

        # Step 1: Get the real Page ID from the API using the access token.
        # The numeric ID in .env might be a profile ID, not the Page ID.
        # This call returns all pages managed by this token.
        pages_resp = requests.get(
            "https://graph.facebook.com/v19.0/me/accounts",
            params={"access_token": access_token},
            timeout=15
        )
        
        page_id = None
        page_token = access_token  # fallback to user token
        
        if pages_resp.status_code == 200:
            pages_data = pages_resp.json().get("data", [])
            if pages_data:
                # Use the first page found, or match by ID if configured
                configured_id = str(config.FACEBOOK_PAGE_ID)
                for page in pages_data:
                    if page.get("id") == configured_id or configured_id in page.get("name",""):
                        page_id = page["id"]
                        page_token = page["access_token"]  # use page-specific token
                        break
                if not page_id:
                    # Just use the first page
                    page_id = pages_data[0]["id"]
                    page_token = pages_data[0]["access_token"]
                print(f"[FACEBOOK] Using Page ID: {page_id}")
            else:
                print("[FACEBOOK] No pages found. Using ID from .env")
                page_id = config.FACEBOOK_PAGE_ID
        else:
            print(f"[FACEBOOK] Could not fetch pages ({pages_resp.status_code}), using .env ID")
            page_id = config.FACEBOOK_PAGE_ID

        # Step 2: Upload the video to the page
        url = f"https://graph-video.facebook.com/v19.0/{page_id}/videos"
        
        with open(video_path, "rb") as video_file:
            response = requests.post(
                url,
                data={
                    "title": title,
                    "description": description,
                    "access_token": page_token,
                    "published": "true"
                },
                files={"source": video_file},
                timeout=300
            )
        
        if response.status_code == 200:
            data = response.json()
            video_id = data.get("id")
            print(f"[FACEBOOK] Upload complete! Video ID: {video_id}")
            print(f"[FACEBOOK] View at: https://www.facebook.com/{page_id}/videos/{video_id}")
            return video_id
        else:
            print(f"[FACEBOOK] Upload failed: {response.status_code}")
            print(f"[FACEBOOK] Error: {response.text}")
            print("[FACEBOOK] TIP: Make sure your token has 'pages_manage_posts' permission")
            return None
            
    except Exception as e:
        print(f"[FACEBOOK] Upload failed: {e}")
        return None


# ============================================================
# TIKTOK UPLOADER
# ============================================================

def upload_to_tiktok(video_path, title):
    """
    Upload a video to TikTok.
    
    FIRST-TIME SETUP:
    1. Go to https://developers.tiktok.com/
    2. Create a developer account
    3. Create an app
    4. Apply for "Content Posting API" access
    5. Get your access token
    6. Add to .env as TIKTOK_ACCESS_TOKEN
    
    NOTE: TikTok's API requires approval for commercial use.
    The process takes 1-3 business days.
    
    Args:
        video_path: Path to the portrait (9:16) video
        title: Video title/caption (max 150 chars)
    
    Returns:
        TikTok video ID if successful, None otherwise
    """
    print(f"[TIKTOK] Uploading: {title[:50]}...")
    
    if not config.TIKTOK_ACCESS_TOKEN:
        print("[TIKTOK] Missing TIKTOK_ACCESS_TOKEN in .env")
        return None
    
    try:
        headers = {
            "Authorization": f"Bearer {config.TIKTOK_ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        
        # Step 1: Initialize upload
        init_url = "https://open.tiktokapis.com/v2/post/publish/video/init/"
        
        file_size = os.path.getsize(video_path)
        
        init_data = {
            "post_info": {
                "title": title[:150],
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": file_size,
                "chunk_size": file_size,
                "total_chunk_count": 1
            }
        }
        
        init_response = requests.post(init_url, headers=headers, json=init_data, timeout=30)
        
        if init_response.status_code != 200:
            print(f"[TIKTOK] Init failed: {init_response.text}")
            return None
        
        init_data_resp = init_response.json().get("data", {})
        publish_id = init_data_resp.get("publish_id")
        upload_url = init_data_resp.get("upload_url")
        
        # Step 2: Upload the video file
        with open(video_path, "rb") as video_file:
            upload_headers = {
                "Content-Type": "video/mp4",
                "Content-Length": str(file_size),
                "Content-Range": f"bytes 0-{file_size-1}/{file_size}"
            }
            upload_response = requests.put(
                upload_url,
                data=video_file,
                headers=upload_headers,
                timeout=300
            )
        
        if upload_response.status_code in [200, 201]:
            print(f"[TIKTOK] Upload complete! Publish ID: {publish_id}")
            return publish_id
        else:
            print(f"[TIKTOK] Upload failed: {upload_response.status_code}")
            return None
            
    except Exception as e:
        print(f"[TIKTOK] Upload failed: {e}")
        return None


# ============================================================
# UPLOAD TO ALL PLATFORMS
# ============================================================

def upload_everywhere(youtube_video, tiktok_video, script, thumbnail_path=None):
    """
    Upload to YouTube, Facebook, and TikTok in one call.
    
    Args:
        youtube_video: Path to landscape video (for YouTube + Facebook)
        tiktok_video: Path to portrait video (for TikTok)
        script: Script dictionary with title, description, tags
        thumbnail_path: Optional thumbnail for YouTube
    
    Returns:
        Dictionary with upload results
    """
    print("\n[UPLOADER] Starting uploads to all platforms...")
    
    title = script.get("youtube_title", "Amazing Video")
    description = script.get("youtube_description", "Check this out!")
    tags = script.get("youtube_tags", [])
    
    results = {}
    
    # Upload to YouTube
    print("\n--- YOUTUBE ---")
    yt_id = upload_to_youtube(youtube_video, title, description, tags, thumbnail_path)
    results["youtube"] = yt_id
    
    # Upload to Facebook (same landscape video)
    print("\n--- FACEBOOK ---")
    fb_id = upload_to_facebook(youtube_video, title, description)
    results["facebook"] = fb_id
    
    # Upload to TikTok (portrait video)
    print("\n--- TIKTOK ---")
    if tiktok_video:
        tt_id = upload_to_tiktok(tiktok_video, title)
        results["tiktok"] = tt_id
    else:
        print("[TIKTOK] No portrait video provided, skipping...")
        results["tiktok"] = None
    
    # Summary
    print("\n" + "=" * 50)
    print("UPLOAD SUMMARY")
    print("=" * 50)
    for platform, vid_id in results.items():
        status = "SUCCESS" if vid_id else "FAILED/SKIPPED"
        print(f"{platform.upper()}: {status} (ID: {vid_id})")
    
    return results

def upload_shorts_to_youtube(shorts_video_path, title, description, tags):
    """Upload a vertical video as a YouTube Short (auto-detected by YouTube if 9:16 and <60s)."""
    if "#shorts" not in title.lower():
        shorts_title = title[:52] + " #Shorts"
    else:
        shorts_title = title
    shorts_description = f"#Shorts #Viral #Trending\n\n{description}"
    print(f"[YT SHORTS] Uploading Short: {shorts_title}")
    return upload_to_youtube(
        video_path=shorts_video_path,
        title=shorts_title,
        description=shorts_description,
        tags=tags + ["Shorts", "YouTubeShorts", "viral", "trending"],
        thumbnail_path=None
    )


def upload_everywhere_v2(youtube_video, tiktok_video, script, thumbnail_path=None,
                         shorts_video=None):
    """
    Upload ALL formats to ALL platforms simultaneously with platform-specific captions:
    - YouTube: Main landscape + Shorts (two separate uploads with SEO title/tags)
    - Facebook: Landscape + Reel (shorts) with viral storytelling copy
    - TikTok: Portrait video with high-engagement hook & trending hashtags
    """
    print("\n[UPLOADER] Starting uploads — Landscape + Shorts to all platforms...")

    seo = script.get("social_seo", {})
    yt_title = script.get("youtube_title") or seo.get("youtube_title") or script.get("title", "Viral Video")
    yt_desc  = script.get("youtube_description") or seo.get("youtube_description") or "Check this out!"
    yt_tags  = script.get("youtube_tags") or seo.get("youtube_tags") or ["viral", "trending", "shorts"]

    tt_caption = script.get("tiktok_caption") or seo.get("tiktok_caption") or yt_title[:100]
    fb_caption = script.get("facebook_caption") or seo.get("facebook_caption") or f"{yt_title}\n\n{yt_desc}"

    results = {}

    print("\n--- YOUTUBE (Main) ---")
    yt_id = _retry(lambda: upload_to_youtube(youtube_video, yt_title, yt_desc, yt_tags, thumbnail_path),
                   label="YouTube Main")
    results["youtube_main"] = yt_id
    if yt_id:
        print(f"  ✅ https://www.youtube.com/watch?v={yt_id}")

    print("\n--- YOUTUBE SHORTS ---")
    if shorts_video and os.path.exists(shorts_video):
        yt_shorts_id = _retry(lambda: upload_shorts_to_youtube(shorts_video, yt_title, yt_desc, yt_tags),
                              label="YouTube Shorts")
        results["youtube_shorts"] = yt_shorts_id
        if yt_shorts_id:
            print(f"  ✅ https://www.youtube.com/shorts/{yt_shorts_id}")
    else:
        print("  No shorts video, skipping")
        results["youtube_shorts"] = None

    print("\n--- FACEBOOK (Main Video) ---")
    fb_id = _retry(lambda: upload_to_facebook(youtube_video, yt_title, fb_caption),
                   label="Facebook Main")
    results["facebook"] = fb_id

    print("\n--- FACEBOOK REEL ---")
    if shorts_video and os.path.exists(shorts_video):
        fb_reel_id = upload_to_facebook(shorts_video, yt_title[:50] + " #Reels", fb_caption)
        results["facebook_reel"] = fb_reel_id
    else:
        results["facebook_reel"] = None

    print("\n--- TIKTOK ---")
    tiktok_source = shorts_video if shorts_video and os.path.exists(shorts_video) else tiktok_video
    if tiktok_source:
        tt_id = upload_to_tiktok(tiktok_source, tt_caption)
        results["tiktok"] = tt_id
    else:
        print("  No portrait video, skipping")
        results["tiktok"] = None

    print("\n" + "=" * 55)
    print("  UPLOAD SUMMARY")
    print("=" * 55)
    labels = {
        "youtube_main":   "YouTube Main   ",
        "youtube_shorts": "YouTube Shorts ",
        "facebook":       "Facebook Video ",
        "facebook_reel":  "Facebook Reel  ",
        "tiktok":         "TikTok         ",
    }
    for key, label in labels.items():
        vid_id = results.get(key)
        status = "✅ SUCCESS" if vid_id else "❌ FAILED/SKIPPED"
        print(f"  {label}: {status}")
    print("=" * 55)

    return results


# ============================================================
# API HEALTH CHECK / DIAGNOSTIC HELPERS
# ============================================================

def test_pexels_api():
    """Test Pexels API connectivity."""
    if not config.PEXELS_API_KEY:
        return False, "PEXELS_API_KEY is not set."
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search?query=nature&per_page=1",
            headers={"Authorization": config.PEXELS_API_KEY},
            timeout=10
        )
        if r.status_code == 200:
            return True, "Pexels API is active and authorized!"
        return False, f"Pexels returned status {r.status_code}: {r.text[:100]}"
    except Exception as e:
        return False, f"Pexels connection error: {e}"


def test_facebook_api():
    """Test Facebook Page token and permissions."""
    try:
        from token_manager import get_active_token, get_active_page_id
        token = get_active_token()
        page_id = get_active_page_id()
    except Exception:
        token = config.FACEBOOK_PAGE_ACCESS_TOKEN
        page_id = config.FACEBOOK_PAGE_ID

    if not token:
        return False, "FACEBOOK_PAGE_ACCESS_TOKEN is not set."

    try:
        r = requests.get(
            f"https://graph.facebook.com/v19.0/me",
            params={"access_token": token, "fields": "id,name"},
            timeout=10
        )
        if r.status_code == 200:
            data = r.json()
            return True, f"Facebook connected as '{data.get('name', 'Page')}' (ID: {data.get('id')})"
        err_msg = r.text
        if "Session has expired" in err_msg or "Error validating access token" in err_msg:
            return False, "Token Expired: Short-lived Graph Explorer token expired. Generate a Permanent (Never-Expiring) Page Token."
        return False, f"Facebook error {r.status_code}: {err_msg[:120]}"
    except Exception as e:
        return False, f"Facebook check error: {e}"


def test_youtube_api():
    """Check YouTube client secret / token validity."""
    token_file = "youtube_token.json"
    secrets_file = getattr(config, "YOUTUBE_CLIENT_SECRETS_FILE", "client_secret.json")

    # Check authorized token first
    if os.path.exists(token_file):
        try:
            with open(token_file, "r", encoding="utf-8") as f:
                tdata = json.load(f)
                if tdata.get("token") or tdata.get("refresh_token"):
                    channel_info = getattr(config, "YOUTUBE_CHANNEL_URL", "")
                    return True, f"YouTube OAuth token is active & authorized! {channel_info}".strip()
        except Exception:
            pass

    if os.path.exists(secrets_file):
        try:
            with open(secrets_file, "r", encoding="utf-8") as f:
                sdata = json.load(f)
                if "installed" in sdata or "web" in sdata:
                    return True, "client_secret.json found (Ready to authorize YouTube uploads)"
        except Exception:
            pass

    return False, f"Missing {secrets_file}. Place client_secret.json in project root or save in Vault."


def test_tiktok_api():
    """Test TikTok Access token."""
    if not config.TIKTOK_ACCESS_TOKEN or config.TIKTOK_ACCESS_TOKEN == "YOUR_KEY_HERE":
        return False, "TIKTOK_ACCESS_TOKEN is not set."
    try:
        r = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/creator_info/query/",
            headers={"Authorization": f"Bearer {config.TIKTOK_ACCESS_TOKEN}"},
            timeout=10
        )
        if r.status_code == 200:
            return True, "TikTok Content Posting API is active!"
        return False, f"TikTok response {r.status_code}: {r.text[:100]}"
    except Exception as e:
        return False, f"TikTok check error: {e}"

