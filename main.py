"""
main.py
=======
THE MAIN BRAIN of the AI Content Machine.
Run this file to create and upload one video.

Workflow:
  1. Find today's trending topic
  2. Write the video script
  3. Generate AI voiceover
  4. Download stock footage
  5. Build the video
  6. Upload to YouTube + Facebook + TikTok

Run manually:        python main.py
Run with scheduler:  python scheduler.py
"""

import os
import sys
import json
import datetime
from pathlib import Path

# Import all our modules
import config
import trend_finder
import script_generator
import tts_engine
import media_fetcher
import video_builder
import uploader


def create_output_dirs():
    """Create all output directories if they don't exist."""
    for directory in [
        config.OUTPUT_DIR,
        config.VIDEOS_DIR,
        config.AUDIO_DIR,
        config.IMAGES_DIR,
        config.THUMBNAILS_DIR
    ]:
        os.makedirs(directory, exist_ok=True)


def check_api_keys():
    """
    Verify that required API keys are set in .env
    Warn about missing optional ones.
    """
    errors = []
    warnings = []
    
    if not config.ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY is missing")
    
    if not config.PEXELS_API_KEY:
        errors.append("PEXELS_API_KEY is missing")
    
    if not config.FACEBOOK_PAGE_ACCESS_TOKEN:
        warnings.append("FACEBOOK_PAGE_ACCESS_TOKEN not set — Facebook upload will be skipped")
    
    if not config.TIKTOK_ACCESS_TOKEN:
        warnings.append("TIKTOK_ACCESS_TOKEN not set — TikTok upload will be skipped")
    
    if not os.path.exists(config.YOUTUBE_CLIENT_SECRETS_FILE):
        warnings.append(f"{config.YOUTUBE_CLIENT_SECRETS_FILE} not found — YouTube upload will be skipped")
    
    if errors:
        print("\n[ERROR] Missing required API keys:")
        for error in errors:
            print(f"  - {error}")
        print("\nPlease update your .env file. See .env.example for instructions.")
        return False
    
    if warnings:
        print("\n[WARNING] Some uploads will be skipped:")
        for warning in warnings:
            print(f"  - {warning}")
    
    return True


def run_once(dry_run=False):
    """
    Run the complete content creation pipeline once.
    
    Args:
        dry_run: If True, skip uploading (just create the video locally)
    
    Returns:
        Dictionary with results (topic chosen, video paths, upload results)
    """
    start_time = datetime.datetime.now()
    timestamp = start_time.strftime("%Y%m%d_%H%M%S")
    
    print("\n" + "=" * 60)
    print(f"  AI CONTENT MACHINE - Run at {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")
    
    # Step 0: Setup
    create_output_dirs()
    
    if not check_api_keys():
        return None
    
    results = {"timestamp": timestamp, "status": "running"}
    
    try:
        # -------------------------------------------------------
        # STEP 1: Find today's trending topic
        # -------------------------------------------------------
        print("\n📊 STEP 1: Finding today's trending topic...")
        topic_data = trend_finder.find_todays_topic()
        results["topic"] = topic_data
        print(f"  ✅ Topic selected: {topic_data['topic']}")
        
        # -------------------------------------------------------
        # STEP 2: Generate video script
        # -------------------------------------------------------
        print("\n✍️  STEP 2: Writing the video script...")
        script = script_generator.generate_video_script(topic_data)
        
        # Save the script to a JSON file for reference
        script_path = os.path.join(config.OUTPUT_DIR, f"script_{timestamp}.json")
        with open(script_path, "w") as f:
            json.dump(script, f, indent=2)
        
        results["script_path"] = script_path
        print(f"  ✅ Script written ({len(script['scenes'])} scenes)")
        
        # -------------------------------------------------------
        # STEP 3: Generate AI voiceover (FREE with edge-tts)
        # -------------------------------------------------------
        print("\n🎙️  STEP 3: Generating AI voiceover...")
        narration_text = script_generator.get_full_narration_text(script)
        
        audio_path = tts_engine.generate_voiceover(
            text=narration_text,
            output_filename=f"narration_{timestamp}.mp3"
        )
        results["audio_path"] = audio_path
        print(f"  ✅ Voiceover generated")
        
        # -------------------------------------------------------
        # STEP 4: Download stock footage (Landscape for YT/FB)
        # -------------------------------------------------------
        print("\n🎬 STEP 4: Fetching stock footage (landscape for YouTube/Facebook)...")
        scene_videos = media_fetcher.fetch_all_scene_videos(script, for_tiktok=False)
        print(f"  ✅ Downloaded {len(scene_videos)} scene clips")
        
        # -------------------------------------------------------
        # STEP 5a: Build YouTube/Facebook video (1920x1080)
        # -------------------------------------------------------
        print("\n🎞️  STEP 5a: Building landscape video (YouTube/Facebook)...")
        youtube_video_path = video_builder.build_video(
            script=script,
            scene_videos=scene_videos,
            audio_path=audio_path,
            output_name=f"video_{timestamp}",
            for_tiktok=False
        )
        results["youtube_video"] = youtube_video_path
        print(f"  ✅ YouTube/Facebook video: {youtube_video_path}")
        
        # -------------------------------------------------------
        # STEP 5b: Build TikTok video (1080x1920 portrait)
        # -------------------------------------------------------
        print("\n📱 STEP 5b: Fetching portrait footage and building TikTok video...")
        tiktok_scene_videos = media_fetcher.fetch_all_scene_videos(script, for_tiktok=True)
        
        tiktok_video_path = video_builder.build_video(
            script=script,
            scene_videos=tiktok_scene_videos,
            audio_path=audio_path,
            output_name=f"video_{timestamp}",
            for_tiktok=True
        )
        results["tiktok_video"] = tiktok_video_path
        print(f"  ✅ TikTok video: {tiktok_video_path}")
        
        # -------------------------------------------------------
        # STEP 5c: Create thumbnail
        # -------------------------------------------------------
        print("\n🖼️  Generating thumbnail...")
        thumbnail_path = video_builder.create_thumbnail(
            title=script['youtube_title'],
            output_name=f"video_{timestamp}"
        )
        results["thumbnail"] = thumbnail_path
        
        # -------------------------------------------------------
        # STEP 6: Upload to all platforms
        # -------------------------------------------------------
        if dry_run:
            print("\n⏭️  STEP 6: DRY RUN — Skipping upload")
            print(f"  Videos are ready at:")
            print(f"  YouTube/Facebook: {youtube_video_path}")
            print(f"  TikTok: {tiktok_video_path}")
        else:
            print("\n🚀 STEP 6: Uploading to YouTube, Facebook, and TikTok...")
            upload_results = uploader.upload_everywhere(
                youtube_video=youtube_video_path,
                tiktok_video=tiktok_video_path,
                script=script,
                thumbnail_path=thumbnail_path
            )
            results["uploads"] = upload_results
        
        # Done!
        end_time = datetime.datetime.now()
        duration = (end_time - start_time).seconds
        
        results["status"] = "success"
        results["duration_seconds"] = duration
        
        print("\n" + "=" * 60)
        print(f"  ✅ COMPLETE! Total time: {duration} seconds ({duration//60}m {duration%60}s)")
        print("=" * 60)
        
        return results
        
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        results["status"] = "error"
        results["error"] = str(e)
        return results


# ---- ENTRY POINT ----
if __name__ == "__main__":
    # Check for --dry-run flag (test without uploading)
    dry_run = "--dry-run" in sys.argv
    
    if dry_run:
        print("Running in DRY RUN mode — videos will be created but NOT uploaded")
    
    result = run_once(dry_run=dry_run)
    
    if result:
        print(f"\nFinal status: {result.get('status', 'unknown')}")
