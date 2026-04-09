"""
playlist_manager.py
===================
Creates and manages YouTube playlists and local output folders
for each art style batch (60 videos per style).

Features:
  - Creates a YouTube playlist when a new style begins
  - Adds each uploaded video to the current style's playlist
  - Creates local subfolders: output/videos/01_dark_fantasy/ etc.
  - Tracks playlist IDs in: output/playlists.json

Usage in main.py:
    from playlist_manager import get_or_create_playlist, add_video_to_playlist
    playlist_id = get_or_create_playlist(art_style)
    add_video_to_playlist(playlist_id, youtube_video_id)
"""

import os
import json
import config

PLAYLISTS_FILE = "output/playlists.json"


# ── PLAYLIST TRACKING ─────────────────────────────────────────────────────────

def load_playlists():
    """Load saved playlist IDs."""
    if os.path.exists(PLAYLISTS_FILE):
        try:
            with open(PLAYLISTS_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_playlists(data):
    """Save playlist IDs."""
    os.makedirs("output", exist_ok=True)
    with open(PLAYLISTS_FILE, "w") as f:
        json.dump(data, f, indent=2)


# ── YOUTUBE PLAYLIST API ──────────────────────────────────────────────────────

def _get_youtube_service():
    """Get authenticated YouTube service (reuses existing token)."""
    try:
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request

        TOKEN_FILE = "youtube_token.json"
        SCOPES = [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube",
        ]

        if not os.path.exists(TOKEN_FILE):
            print("[PLAYLIST] No youtube_token.json found — skipping playlist creation")
            return None

        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                with open(TOKEN_FILE, "w") as f:
                    f.write(creds.to_json())
            except Exception as e:
                print(f"[PLAYLIST] Token refresh failed: {e}")
                return None

        return build("youtube", "v3", credentials=creds)

    except Exception as e:
        print(f"[PLAYLIST] YouTube service unavailable: {e}")
        return None


def create_youtube_playlist(title, description, privacy="public"):
    """
    Create a new YouTube playlist.
    Returns playlist_id or None if creation fails.
    """
    youtube = _get_youtube_service()
    if not youtube:
        return None

    try:
        response = youtube.playlists().insert(
            part="snippet,status",
            body={
                "snippet": {
                    "title": title[:150],
                    "description": description[:5000],
                    "defaultLanguage": "en"
                },
                "status": {
                    "privacyStatus": privacy
                }
            }
        ).execute()

        playlist_id = response.get("id")
        print(f"[PLAYLIST] Created YouTube playlist: '{title}' (ID: {playlist_id})")
        return playlist_id

    except Exception as e:
        print(f"[PLAYLIST] Failed to create playlist '{title}': {e}")
        return None


def add_video_to_playlist(playlist_id, video_id):
    """
    Add a video to a YouTube playlist.
    Returns True on success, False on failure.
    """
    if not playlist_id or not video_id:
        return False

    youtube = _get_youtube_service()
    if not youtube:
        return False

    try:
        youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {
                        "kind": "youtube#video",
                        "videoId": video_id
                    }
                }
            }
        ).execute()

        print(f"[PLAYLIST] Added video {video_id} to playlist {playlist_id}")
        return True

    except Exception as e:
        print(f"[PLAYLIST] Failed to add video to playlist: {e}")
        return False


# ── MAIN INTERFACE ────────────────────────────────────────────────────────────

def get_or_create_playlist(art_style):
    """
    Get the existing playlist ID for this art style, or create a new one.

    Args:
        art_style: dict from art_style_manager.ART_STYLES

    Returns:
        YouTube playlist ID string, or None if unavailable
    """
    playlists = load_playlists()
    style_id  = art_style["id"]

    if style_id in playlists:
        pid = playlists[style_id]
        print(f"[PLAYLIST] Using existing playlist for '{art_style['name']}': {pid}")
        return pid

    # Create a new playlist for this style
    playlist_id = create_youtube_playlist(
        title=art_style["playlist_title"],
        description=art_style["playlist_description"]
    )

    if playlist_id:
        playlists[style_id] = playlist_id
        save_playlists(playlists)

    return playlist_id


def get_style_output_folder(art_style, base_dir="output/videos"):
    """
    Get (and create) the local output folder for this art style.

    Returns: path string like "output/videos/01_dark_fantasy"
    """
    folder = os.path.join(base_dir, art_style["folder"])
    os.makedirs(folder, exist_ok=True)
    return folder


def record_upload(art_style, youtube_id, shorts_id, title):
    """
    Record a successful upload in the style's local log.
    Saves to: output/videos/{style_folder}/uploads.json
    """
    folder   = get_style_output_folder(art_style)
    log_path = os.path.join(folder, "uploads.json")

    uploads = []
    if os.path.exists(log_path):
        try:
            with open(log_path) as f:
                uploads = json.load(f)
        except Exception:
            pass

    import datetime
    uploads.append({
        "title":      title,
        "youtube_id": youtube_id,
        "shorts_id":  shorts_id,
        "url":        f"https://www.youtube.com/watch?v={youtube_id}" if youtube_id else None,
        "shorts_url": f"https://www.youtube.com/shorts/{shorts_id}" if shorts_id else None,
        "uploaded_at": datetime.datetime.now().isoformat()
    })

    with open(log_path, "w") as f:
        json.dump(uploads, f, indent=2)

    print(f"[PLAYLIST] Recorded upload to {log_path}")


# ── TEST ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from art_style_manager import get_current_style

    style = get_current_style()
    print(f"Current style: {style['name']}")
    print(f"Output folder: {get_style_output_folder(style)}")

    playlists = load_playlists()
    print(f"Saved playlists: {playlists}")
