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
import requests
import config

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
    
    if not config.FACEBOOK_PAGE_ACCESS_TOKEN or not config.FACEBOOK_PAGE_ID:
        print("[FACEBOOK] Missing PAGE_ACCESS_TOKEN or PAGE_ID in .env")
        return None
    
    try:
        page_id = config.FACEBOOK_PAGE_ID
        access_token = config.FACEBOOK_PAGE_ACCESS_TOKEN
        
        url = f"https://graph-video.facebook.com/{page_id}/videos"
        
        with open(video_path, "rb") as video_file:
            response = requests.post(
                url,
                data={
                    "title": title,
                    "description": description,
                    "access_token": access_token,
                    "published": "true"
                },
                files={"source": video_file},
                timeout=300  # 5 minutes timeout for large files
            )
        
        if response.status_code == 200:
            data = response.json()
            video_id = data.get("id")
            print(f"[FACEBOOK] Upload complete! Video ID: {video_id}")
            print(f"[FACEBOOK] View at: https://www.facebook.com/video/{video_id}")
            return video_id
        else:
            print(f"[FACEBOOK] Upload failed: {response.status_code}")
            print(f"[FACEBOOK] Error: {response.text}")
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
