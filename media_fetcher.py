"""
media_fetcher.py
================
Downloads FREE stock videos and images from Pexels.
Pexels is 100% free — no copyright issues for commercial use!

For each scene in your script, this fetches a matching stock video.
"""

import os
import requests
import json
import config


def search_pexels_videos(query, per_page=5, orientation="landscape"):
    """
    Search Pexels for free stock videos.
    
    Args:
        query: Search term (e.g., "person using smartphone")
        per_page: How many results to return
        orientation: "landscape" for YouTube, "portrait" for TikTok
    
    Returns:
        List of video data dictionaries
    """
    headers = {"Authorization": config.PEXELS_API_KEY}
    
    params = {
        "query": query,
        "per_page": per_page,
        "orientation": orientation,
        "size": "medium"
    }
    
    response = requests.get(
        "https://api.pexels.com/videos/search",
        headers=headers,
        params=params,
        timeout=30
    )
    
    if response.status_code == 200:
        data = response.json()
        return data.get("videos", [])
    else:
        print(f"[MEDIA] Pexels error: {response.status_code}")
        return []


def download_video_for_scene(query, scene_number, duration_hint=10, for_tiktok=False):
    """
    Download a stock video for a specific scene.
    
    Args:
        query: What to search for (from script's visual_description)
        scene_number: Scene number (used for filename)
        duration_hint: How long the scene should be in seconds
        for_tiktok: If True, get portrait video; if False, get landscape
    
    Returns:
        Path to the downloaded video file
    """
    orientation = "portrait" if for_tiktok else "landscape"
    
    print(f"[MEDIA] Fetching video for scene {scene_number}: '{query}'")
    
    # Search Pexels
    videos = search_pexels_videos(query, per_page=5, orientation=orientation)
    
    if not videos:
        # Try a simpler/broader search if specific search fails
        simple_query = query.split()[0]  # Just the first word
        print(f"[MEDIA] No results, trying simpler search: '{simple_query}'")
        videos = search_pexels_videos(simple_query, per_page=5, orientation=orientation)
    
    if not videos:
        print(f"[MEDIA] Could not find video for scene {scene_number}")
        return None
    
    # Pick the best quality video file
    best_video = None
    for video in videos:
        video_files = video.get("video_files", [])
        
        # Find an HD file
        for vf in video_files:
            width = vf.get("width", 0)
            if width >= 1280:  # At least 720p
                if best_video is None or width > best_video.get("width", 0):
                    best_video = vf
    
    # Fallback to any file if no HD found
    if not best_video and videos[0].get("video_files"):
        best_video = videos[0]["video_files"][0]
    
    if not best_video:
        print(f"[MEDIA] No downloadable file found for scene {scene_number}")
        return None
    
    # Download the video
    video_url = best_video.get("link")
    output_path = os.path.join(config.IMAGES_DIR, f"scene_{scene_number:02d}.mp4")
    
    os.makedirs(config.IMAGES_DIR, exist_ok=True)
    
    print(f"[MEDIA] Downloading: {video_url[:60]}...")
    
    response = requests.get(video_url, stream=True, timeout=60)
    
    if response.status_code == 200:
        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"[MEDIA] Scene {scene_number} saved: {output_path}")
        return output_path
    else:
        print(f"[MEDIA] Download failed for scene {scene_number}: {response.status_code}")
        return None


def fetch_all_scene_videos(script, for_tiktok=False):
    """
    Download stock videos for ALL scenes in a script.
    
    Args:
        script: Script dictionary from script_generator.py
        for_tiktok: True for portrait videos (TikTok)
    
    Returns:
        Dictionary mapping scene_number to video file path
    """
    print(f"[MEDIA] Fetching videos for {len(script['scenes'])} scenes...")
    
    scene_videos = {}
    
    for scene in script['scenes']:
        scene_num = scene['scene_number']
        query = scene.get('visual_description', scene.get('scene_name', 'technology'))
        duration = scene.get('duration_seconds', 10)
        
        video_path = download_video_for_scene(
            query=query,
            scene_number=scene_num,
            duration_hint=duration,
            for_tiktok=for_tiktok
        )
        
        if video_path:
            scene_videos[scene_num] = video_path
        else:
            # Use a generic fallback search
            fallback_path = download_video_for_scene(
                query="technology business",
                scene_number=scene_num,
                for_tiktok=for_tiktok
            )
            scene_videos[scene_num] = fallback_path
    
    successful = sum(1 for v in scene_videos.values() if v is not None)
    print(f"[MEDIA] Downloaded {successful}/{len(script['scenes'])} scene videos")
    
    return scene_videos


# ---- TEST ----
if __name__ == "__main__":
    print("=" * 50)
    print("TESTING MEDIA FETCHER")
    print("=" * 50)
    
    os.makedirs(config.IMAGES_DIR, exist_ok=True)
    
    # Test a single video download
    path = download_video_for_scene("person using smartphone", scene_number=1)
    
    if path:
        print(f"\nSuccess! Video saved at: {path}")
    else:
        print("\nFailed. Check your PEXELS_API_KEY in .env")
